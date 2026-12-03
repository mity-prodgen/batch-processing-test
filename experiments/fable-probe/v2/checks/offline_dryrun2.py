"""Offline check of the v2 probe: no API calls.

    python experiments/fable-probe/v2/checks/offline_dryrun2.py

1. Builds all 8 x 135 Message Batches requests and checks them (model, effort, no thinking or
   system field, max_tokens 64,000, valid unique custom_ids, 45 prompts x 3 repeats).
2. Writes synthetic batch results into a temporary folder: Opus output = a per-prompt base x an
   effort factor (low 0.5, medium 1, high 2, xhigh 3), Fable = 2x Opus at the same effort, the
   3 repeats at 0.9 / 1.0 / 1.1 of it. Coding replies are the reference solutions (Fable) or
   the buggy / missing code (opus-low), graded by really running the tests. opus-xhigh gets a
   refusal, a truncation and an errored request. Then builds the report and checks: the
   Fable / Opus ratio is exactly 2.00 (interval 2.00-2.00) and read as "Fable more" at medium,
   the defaults ratio is 4.00, Fable high -> medium is 0.50, accuracy and flags are right,
   verify_totals2 passes, and it fails after one row is tampered with.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
sys.path.insert(0, str(V2))
sys.path.insert(0, str(HERE))

from anthropic.types import Message  # noqa: E402

import probe2  # noqa: E402
import report2  # noqa: E402
import verify_totals2  # noqa: E402

failures = []


def check(cond, what):
    if not cond:
        failures.append(what)
        print("FAIL", what)


# ------------------------------------------------------------------ 1. payloads
items = probe2.probe_items()
check(len(items) == 45, "45 prompts")
reqs = probe2.requests_for(items, 3)
check(len(reqs) == 135 and len({r["custom_id"] for r in reqs}) == 135, "135 unique custom_ids")
for config, c in probe2.CONFIGS.items():
    prov = probe2.make(config)
    for r in reqs:
        p = prov._params(r["item"])
        check(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", r["custom_id"]) is not None, f"custom_id {r['custom_id']}")
        check(p["model"] == c["model"] and p["output_config"] == {"effort": c["effort"]},
              f"{config}: model/effort")
        check(set(p) == {"model", "max_tokens", "messages", "output_config"}, f"{config}: fields {set(p)}")
        check(p["max_tokens"] == 64_000, f"{config}: max_tokens")
print(f"payloads: {len(probe2.CONFIGS)} configs x {len(reqs)} requests checked")
print("  example:", json.dumps(probe2.make("fable-xhigh")._params(items[0]))[:240])

# ------------------------------------------------------------------ 2. synthetic run
tmp = Path(tempfile.mkdtemp(prefix="v2-dryrun-"))
fake = tmp / "v2"
(fake / "results" / "raw").mkdir(parents=True)
(fake / "data").mkdir()
(fake / "data" / "items.json").write_text(probe2.ITEMS.read_text())
probe2.RAW = fake / "results" / "raw"
probe2.STATE = fake / "results" / "state.json"
report2.RESULTS, report2.STATE = fake / "results", fake / "results" / "state.json"
verify_totals2.V2, verify_totals2.RAW = fake, fake / "results" / "raw"

FACTOR = {"low": 0.5, "medium": 1, "high": 2, "xhigh": 3}
REP = {1: 0.9, 2: 1.0, 3: 1.1}


def reply_for(config, it):
    if it["kind"] == "reasoning":
        key = it["key"] + (1 if config == "opus-low" else 0)
        return f"Working...\n\nANSWER: {key}"
    if config == "opus-low":
        return it["buggy"] and f"```python\n{it['buggy']}\n```" or "I would use a loop."
    return f"Here is the code:\n```python\n{it['ref']}\n```"


state = {}
for config, c in probe2.CONFIGS.items():
    rows = []
    mult = FACTOR[c["effort"]] * (2 if c["family"] == "fable" else 1)
    for k, q in enumerate(reqs):
        it, rep = q["item"], int(q["custom_id"].split("__")[1])
        base = 400 + 37 * items.index(it)
        out = round(base * mult * REP[rep])
        stop = "end_turn"
        if config == "opus-xhigh" and k == 0:
            rows.append(probe2.record("anthropic", c["model"], "batch", q["custom_id"], "errored",
                                      error={"type": "overloaded_error"},
                                      raw={"custom_id": q["custom_id"], "result": {"type": "errored"}}))
            continue
        if config == "opus-xhigh" and k == 1:
            stop = "refusal"
        if config == "opus-xhigh" and k == 2:
            stop, out = "max_tokens", 64_000
        think = out - 20
        content = [{"type": "thinking", "thinking": "", "signature": "s"}]
        if stop != "refusal":
            content.append({"type": "text", "text": reply_for(config, it)})
        msg = Message.model_validate({
            "id": "m", "type": "message", "role": "assistant", "model": c["model"],
            "content": content, "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 150, "output_tokens": out,
                      "output_tokens_details": {"thinking_tokens": think}}})
        f = probe2.V2Provider._fields(msg)
        f["raw"] = msg.model_dump(mode="json")
        rows.append(probe2.record("anthropic", c["model"], "batch", q["custom_id"], "succeeded", **f))
    probe2.write_jsonl(probe2.raw_path(config, "batch"), probe2.enrich(rows, config, items))
    n_err = sum(r["status"] == "errored" for r in rows)
    state[config] = {**c, "config": config, "batch_id": f"msgbatch_{config}", "status": "done",
                     "final_status": "ended", "repeats": 3, "n": 135,
                     "submitted_at": "2026-12-02T20:00:00+00:00",
                     "completed_at": "2026-12-02T20:41:05+00:00", "completed_at_source": "provider",
                     "counts": {"processing": 0, "succeeded": 135 - n_err, "errored": n_err,
                                "canceled": 0, "expired": 0}}
probe2.save_json(probe2.STATE, state)

report2.write_all()
summary = (fake / "results" / "summary.md").read_text()
cs = report2.collect()

r_med = report2.compare(cs, "fable-medium", "opus-medium", 0)["all"]
check(abs(r_med["geo"] - 2) < 1e-3 and abs(r_med["tot"] - 2) < 1e-3, f"medium ratio 2.00 ({r_med['geo']})")
check(abs(r_med["geo_ci"][0] - 2) < 1e-3 and abs(r_med["geo_ci"][1] - 2) < 1e-3, "medium interval 2.00-2.00")
check(report2.verdict(r_med["geo_ci"]) == "Fable more", "medium read as Fable more")
r_def = report2.compare(cs, "fable-high", "opus-medium", 0)["all"]
check(abs(r_def["geo"] - 4) < 1e-3, f"defaults ratio 4.00 ({r_def['geo']})")
r_step = report2.compare(cs, "fable-medium", "fable-high", 0)["all"]
check(abs(r_step["geo"] - 0.5) < 1e-3, "Fable high -> medium 0.50")
check(report2.verdict((0.85, 1.2)) == "about the same" and report2.verdict((0.7, 1.4)) == "not settled"
      and report2.verdict((0.5, 0.79)) == "Fable fewer", "reading rule")
check(cs["fable-high"]["correct"]["all"] == 135, f"fable-high all correct ({cs['fable-high']['correct']['all']})")
big = next(i for i in items if i["kind"] == "reasoning" and i["key"] > 100_000)
check(not probe2.grade(big, f"ANSWER: {big['key'] + 1}")["correct"] and probe2.grade(big, f"ANSWER: {big['key']:,}")["correct"], "exact integer grading")
check(cs["opus-low"]["correct"]["all"] == 0, f"opus-low all wrong ({cs['opus-low']['correct']['all']})")
check(cs["opus-xhigh"]["refused"] == 1 and cs["opus-xhigh"]["truncated"] == 1
      and cs["opus-xhigh"]["failed"] == 1, "opus-xhigh flags")
check(abs(cs["fable-low"]["cv_median"] - 0.1) < 1e-3, "run-to-run variation 10%")
check("RESULT: PASS" in summary, "verify_totals2 passes on consistent data")
check("| **Defaults: Fable high ÷ Opus medium** | 4.00× | 4.00–4.00 |" in summary, "defaults row in summary")
check("| Fable 5.2 | high → medium | 0.50× |" in summary, "step row in summary")

rows = probe2.read_jsonl(probe2.raw_path("fable-low", "batch"))
rows[7]["output_tokens"] += 1
probe2.write_jsonl(probe2.raw_path("fable-low", "batch"), rows)
lines = verify_totals2.run(report2.collect())
check(not verify_totals2.run.ok, "verify_totals2 catches a tampered row")

print("\n".join(summary.splitlines()[:40]))
print(f"\n(temp results in {fake})")
print("\nOFFLINE DRY RUN v2:", "PASS" if not failures else f"FAIL ({len(failures)})")
sys.exit(1 if failures else 0)
