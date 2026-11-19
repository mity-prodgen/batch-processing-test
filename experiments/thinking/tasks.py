"""The two tasks: request items, answer keys and grading.

easy  1,000 support tickets from data/tickets.jsonl, same system prompt, user prompt
      and label parser as the original run (providers.SYSTEM_PROMPT / parse_label).
hard  200 templated trap questions from experiments/thinking/data/hard.jsonl.
harder 100 multi-step trap questions from experiments/thinking/data/harder.jsonl
      (added when the sync sample showed `hard` at ceiling).
compute 100 questions needing long exact computation (counting, dates, digit sums...)
      from experiments/thinking/data/compute.jsonl; no trap answer.
      For all three, the model must end with "ANSWER: <number>"; the last such line is graded.
"""
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

import dataset  # noqa: E402  (the original ticket generator)
import hard_dataset  # noqa: E402
import compute_dataset  # noqa: E402
import harder_dataset  # noqa: E402
from providers import SYSTEM_PROMPT, parse_label, user_prompt  # noqa: E402

# Answer-only on purpose: the experiment varies hidden thinking, so the visible reply
# is held to the final line. If a model writes visible reasoning anyway, it shows up
# as answer tokens in the report.
HARD_SYSTEM = (
    "Solve the problem. Reply with only one line in the form ANSWER: <number> . "
    "Use a plain number: no units, currency symbols or words."
)

TASKS = ("easy", "hard", "harder", "compute")
NUMERIC_TASKS = ("hard", "harder", "compute")
TRAP_TASKS = ("hard", "harder")          # tasks whose items have an intuitive wrong answer
_GENERATORS = {"hard": hard_dataset, "harder": harder_dataset, "compute": compute_dataset}


def load(task: str) -> list[dict]:
    """-> [{"id", "system", "user", "key", ...}] in a stable order."""
    if task == "easy":
        tickets = dataset.load_or_create(ROOT / "data" / "tickets.jsonl", 1000)
        return [{"id": t["id"], "system": SYSTEM_PROMPT, "user": user_prompt(t["text"]),
                 "key": t["label"]} for t in tickets]
    if task in NUMERIC_TASKS:
        gen = _GENERATORS[task]
        return [{"id": it["id"], "system": HARD_SYSTEM, "user": it["question"],
                 "key": it["answer"], "intuitive": it["intuitive"], "family": it["family"]}
                for it in gen.load_or_create()]
    raise ValueError(task)


# --------------------------------------------------------------------------- grading
_ANSWER_RE = re.compile(r"ANSWER\s*[:：]\s*\**\s*([^\n]*)", re.IGNORECASE)
_NUM_RE = re.compile(r"[-−–]?\s*\d[\d,]*(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?|[-−–]?\.\d+")


def parse_number(text: str | None) -> float | None:
    """Value on the last 'ANSWER:' line. Tolerates $, commas, %, units, bold markers,
    unicode minus and simple fractions (3/4). None if there is no ANSWER line or no number."""
    matches = _ANSWER_RE.findall(text or "")
    if not matches:
        return None
    m = _NUM_RE.search(matches[-1])
    if not m:
        return None
    s = m.group(0).replace(",", "").replace(" ", "").replace("−", "-").replace("–", "-")
    try:
        if "/" in s:
            a, b = s.split("/")
            return float(a) / float(b)
        return float(s)
    except (ValueError, ZeroDivisionError):
        return None


def same(a: float | None, b: float) -> bool:
    return a is not None and math.isclose(a, float(b), rel_tol=1e-4, abs_tol=1e-6)


def grade(task: str, item: dict, text: str | None) -> dict:
    """-> {"parsed", "correct", "fell_for_trap"} (fell_for_trap is None on easy and on
    compute, whose items have no trap answer). The numeric tasks are graded the same way."""
    if task == "easy":
        label = parse_label(text)
        return {"parsed": label, "correct": label == item["key"], "fell_for_trap": None}
    value = parse_number(text)
    trap = item.get("intuitive")
    return {"parsed": value, "correct": same(value, item["key"]),
            "fell_for_trap": None if trap is None else same(value, trap)}


# A reply counts as showing visible working when, after removing its final ANSWER line,
# more than this many characters of text remain. A short preamble ("Sure.") stays under it.
VISIBLE_WORKING_CHARS = 40


def visible_working(text: str | None) -> bool:
    """True when the reply contains working beyond the answer line (numeric tasks only).
    Judged from the text, not token counts, so it means the same across providers."""
    text = (text or "").strip()
    lines = text.splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if _ANSWER_RE.search(lines[i]):
            del lines[i]
            break
    rest = "".join(lines).replace("*", "").strip()
    return len(rest) > VISIBLE_WORKING_CHARS


def truncated(provider: str, raw: dict | None) -> bool:
    """True when the provider says the output cap was hit."""
    raw = raw or {}
    if provider == "anthropic":
        msg = raw.get("result", {}).get("message", raw) if "result" in raw else raw
        return msg.get("stop_reason") == "max_tokens"
    if provider == "openai":
        body = raw.get("response", {}).get("body", raw) if "response" in raw else raw
        return ((body.get("choices") or [{}])[0].get("finish_reason")) == "length"
    if provider == "gemini":
        cand = (raw.get("candidates") or [{}])[0]
        return (cand.get("finish_reason") or cand.get("finishReason")) == "MAX_TOKENS"
    return False
