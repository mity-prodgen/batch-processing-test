"""Metrics, report files and self-checks for the thinking experiment.

    python experiments/thinking/analyze.py      # same as `run.py report`

Reads results/raw/<config>/<task>_{batch,sync}.jsonl, results/state.json and the
repo's prices.yaml; writes results/summary.md, details.md, results.csv, spot_check.md.
"""
import csv
import json
import math
import random
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import yaml  # noqa: E402

from configs import CONFIGS, PAIRS  # noqa: E402
from report import cost, fmt_duration, turnaround_s  # noqa: E402  (original harness helpers)
from tasks import NUMERIC_TASKS, TASKS, TRAP_TASKS, VISIBLE_WORKING_CHARS, load, visible_working  # noqa: E402


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def pct(xs, q):
    """Nearest-rank percentile."""
    xs = sorted(xs)
    if not xs:
        return 0
    return xs[max(0, math.ceil(q * len(xs)) - 1)]


# --------------------------------------------------------------------------- usage straight from raw
def raw_usage(provider: str, raw: dict | None) -> tuple[int, int, int]:
    """(input, billed output, thinking) read directly from the provider's own response,
    independent of the record fields. Used only to cross-check the totals."""
    raw = raw or {}
    if provider == "anthropic":
        if "result" in raw:
            raw = (raw["result"] or {}).get("message") or {}
        u = raw.get("usage") or {}
        return (u.get("input_tokens") or 0, u.get("output_tokens") or 0,
                (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0)
    if provider == "openai":
        if "response" in raw:
            raw = (raw["response"] or {}).get("body") or {}
        u = raw.get("usage") or {}
        return (u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0,
                (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
    u = raw.get("usage_metadata") or raw.get("usageMetadata") or {}
    g = lambda s, c: u.get(s) or u.get(c) or 0  # noqa: E731
    th = g("thoughts_token_count", "thoughtsTokenCount")
    return (g("prompt_token_count", "promptTokenCount"),
            g("candidates_token_count", "candidatesTokenCount") + th, th)


# --------------------------------------------------------------------------- per config x task
def metrics(results: Path, prices: dict, state: dict) -> dict:
    out = {}
    for config, c in CONFIGS.items():
        price = prices[c["provider"]]
        for task in TASKS:
            rows = read_jsonl(results / "raw" / config / f"{task}_batch.jsonl")
            if not rows:
                continue
            sync = read_jsonl(results / "raw" / config / f"{task}_sync.jsonl")
            ok = [r for r in rows if r["status"] == "succeeded"]
            billed = [r for r in rows if r["input_tokens"] or r["output_tokens"]]
            n = len(rows)
            correct = sum(r["correct"] for r in rows)
            in_tok = sum(r["input_tokens"] for r in billed)
            out_tok = sum(r["output_tokens"] for r in billed)
            think = [r["thinking_tokens"] for r in ok]
            batch_cost = cost(in_tok, out_tok, price["batch"])
            std_cost = cost(in_tok, out_tok, price["standard"])
            st = state.get(f"{config}/{task}", {})
            lat = [r["latency_s"] for r in sync if r["status"] == "succeeded"]
            # numeric tasks only: replies that reasoned in the visible text despite the answer-only prompt
            vis = [r for r in ok if visible_working(r["output_text"])] if task in NUMERIC_TASKS else []
            terse = [r for r in ok if not visible_working(r["output_text"])] if task in NUMERIC_TASKS else []
            out[(config, task)] = {
                "config": config, "task": task, "provider": c["provider"],
                "model": rows[0]["model"], "setting": c["setting"],
                "n": n, "ok": len(ok),
                "status_counts": dict(Counter(r["status"] for r in rows)),
                "truncated": sum(r["truncated"] for r in rows),
                "correct": correct, "accuracy": correct / n,
                "trap": (sum(bool(r["fell_for_trap"]) for r in rows) if task in TRAP_TASKS else None),
                "visible": len(vis) if task in NUMERIC_TASKS else None,
                "visible_correct": sum(r["correct"] for r in vis),
                "terse_n": len(terse), "terse_correct": sum(r["correct"] for r in terse),
                "input_tokens": in_tok, "output_tokens": out_tok,
                "thinking_tokens": sum(r["thinking_tokens"] for r in billed),
                "answer_tokens": sum(r["answer_tokens"] for r in billed),
                "think_median": statistics.median(think) if think else 0,
                "think_p90": pct(think, 0.9), "think_max": max(think, default=0),
                "think_mean": statistics.mean(think) if think else 0,
                "top10": sorted(ok, key=lambda r: -r["thinking_tokens"])[:10],
                "batch_cost": batch_cost, "std_cost": std_cost,
                "per_1k_correct": batch_cost / correct * 1000 if correct else None,
                "per_1k_correct_std": std_cost / correct * 1000 if correct else None,
                "turnaround": turnaround_s(st), "batch_id": st.get("batch_id"),
                "submitted_at": st.get("submitted_at"), "completed_at": st.get("completed_at"),
                "lat_median": statistics.median(lat) if lat else None,
                "lat_max": max(lat) if lat else None, "sync_n": len(sync),
                "sync_cost": sum(cost(r["input_tokens"], r["output_tokens"], price["standard"])
                                 for r in sync),
                "rows": rows,
            }
    return out


def comparisons(m: dict) -> list[dict]:
    """Flips and marginal cost between settings of the same model on the same items."""
    steps = []
    for provider, (lo, hi) in PAIRS.items():
        steps.append((provider, lo, hi))
        if provider == "gemini":
            steps += [(provider, "gemini-low", "gemini-medium"),
                      (provider, "gemini-medium", "gemini-high")]
    out = []
    for provider, lo, hi in steps:
        for task in TASKS:
            a, b = m.get((lo, task)), m.get((hi, task))
            if not (a and b):
                continue
            ra = {r["id"]: r["correct"] for r in a["rows"]}
            rb = {r["id"]: r["correct"] for r in b["rows"]}
            common = ra.keys() & rb.keys()
            w2r = sum(1 for i in common if not ra[i] and rb[i])
            r2w = sum(1 for i in common if ra[i] and not rb[i])
            dc = b["correct"] - a["correct"]
            out.append({
                "provider": provider, "task": task, "low": lo, "high": hi, "items": len(common),
                "w2r": w2r, "r2w": r2w, "net": w2r - r2w, "d_correct": dc,
                "d_cost_batch": b["batch_cost"] - a["batch_cost"],
                "d_cost_std": b["std_cost"] - a["std_cost"],
                "marginal_batch": (b["batch_cost"] - a["batch_cost"]) / dc if dc > 0 else None,
                "marginal_std": (b["std_cost"] - a["std_cost"]) / dc if dc > 0 else None,
            })
    return out


# --------------------------------------------------------------------------- checks
def checks(results: Path, m: dict, prices: dict) -> list[tuple[str, str, str]]:
    """-> [(check, 'confirmed' | 'CORRECTED NEEDED', detail)]"""
    out = []
    # 1. totals recomputed straight from the provider usage inside each raw response
    mism = []
    for (config, task), x in m.items():
        ri = ro = rt = 0
        for r in x["rows"]:
            i, o, t = raw_usage(x["provider"], r.get("raw"))
            ri, ro, rt = ri + i, ro + o, rt + t
        price = prices[x["provider"]]
        if (ri, ro, rt) != (x["input_tokens"], x["output_tokens"], x["thinking_tokens"]) or \
                abs(cost(ri, ro, price["batch"]) - x["batch_cost"]) > 1e-9:
            mism.append(f"{config}/{task}: raw ({ri}, {ro}, {rt}) vs table "
                        f"({x['input_tokens']}, {x['output_tokens']}, {x['thinking_tokens']})")
    out.append(("Token and cost totals recomputed from the raw provider usage fields",
                "confirmed" if not mism else "MISMATCH",
                f"{len(m)} config x task pairs match" if not mism else "; ".join(mism)))
    # 2. no double counting: each dataset item exactly once per pair, sync rows kept apart
    probs = []
    for task in TASKS:
        ids = [it["id"] for it in load(task)]
        for (config, t), x in m.items():
            if t != task:
                continue
            got = Counter(r["id"] for r in x["rows"])
            dup = [i for i, k in got.items() if k > 1]
            missing = set(ids) - got.keys()
            extra = got.keys() - set(ids)
            if dup or missing or extra:
                probs.append(f"{config}/{task}: {len(dup)} duplicated, {len(missing)} missing, "
                             f"{len(extra)} unknown ids")
            if any(r.get("mode") != "batch" for r in x["rows"]):
                probs.append(f"{config}/{task}: non-batch rows in the batch file")
    out.append(("No request double-counted (each item exactly once per config x task; "
                "sync sample excluded from batch totals)",
                "confirmed" if not probs else "PROBLEM",
                "every pair has exactly one row per dataset item" if not probs else "; ".join(probs)))
    # 3. batch ids distinct
    bids = [x["batch_id"] for x in m.values() if x["batch_id"]]
    out.append(("Each config x task came from its own batch",
                "confirmed" if len(bids) == len(set(bids)) else "PROBLEM",
                f"{len(set(bids))} distinct batch ids"))
    return out


def spot_check(m: dict, per_task: int = 20, seed: int = 99) -> str:
    rng = random.Random(seed)
    lines = ["# Grading spot check", "",
             f"{per_task} random graded responses per task (seed {seed}), drawn across all "
             "configs. Read each row: does `parsed` match what the reply says, and is "
             "`correct` right given `expected`?", ""]
    for task in TASKS:
        pool = [r for (c, t), x in m.items() if t == task for r in x["rows"]]
        if not pool:
            continue
        lines += [f"## {task}", "", "| config | id | reply (last 120 chars) | parsed | expected "
                  "| correct | trap | visible working |", "|---|---|---|---|---|---|---|---|"]
        for r in rng.sample(pool, min(per_task, len(pool))):
            reply = (r["output_text"] or "").strip().replace("\n", " ⏎ ").replace("|", "\\|")[-120:]
            lines.append(f"| {r['config']} | {r['id']} | {reply} | {r['parsed']} | {r['expected']} "
                         f"| {r['correct']} | {r.get('fell_for_trap')} "
                         f"| {visible_working(r['output_text']) if task in NUMERIC_TASKS else '–'} |")
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- writing
def money(x, nd=4):
    return "n/a" if x is None else f"${x:,.{nd}f}"


def write_all(results: Path) -> None:
    prices = yaml.safe_load((ROOT / "prices.yaml").read_text())
    state = json.loads((results / "state.json").read_text()) if (results / "state.json").exists() else {}
    m = metrics(results, prices, state)
    comps = comparisons(m)
    chk = checks(results, m, prices)
    order = [(c, t) for t in TASKS for c in CONFIGS if (c, t) in m]

    # CSV for charting
    with (results / "results.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["config", "task", "accuracy", "thinking_tokens", "cost", "cost_per_1k_correct",
                    "provider", "model", "setting", "n", "correct", "trap_rate",
                    "thinking_tokens_total", "answer_tokens_total", "thinking_median",
                    "thinking_p90", "thinking_max", "cost_standard",
                    "cost_per_1k_correct_standard", "truncated", "failed", "turnaround_s",
                    "visible_working_rate", "accuracy_answer_only", "accuracy_visible_working"])
        for k in order:
            x = m[k]
            w.writerow([x["config"], x["task"], round(x["accuracy"], 4), round(x["think_mean"], 1),
                        round(x["batch_cost"], 6),
                        None if x["per_1k_correct"] is None else round(x["per_1k_correct"], 6),
                        x["provider"], x["model"], x["setting"], x["n"], x["correct"],
                        None if x["trap"] is None else round(x["trap"] / x["n"], 4),
                        x["thinking_tokens"], x["answer_tokens"], x["think_median"],
                        x["think_p90"], x["think_max"], round(x["std_cost"], 6),
                        None if x["per_1k_correct_std"] is None else round(x["per_1k_correct_std"], 6),
                        x["truncated"], x["n"] - x["ok"],
                        None if x["turnaround"] is None else round(x["turnaround"]),
                        None if x["visible"] is None else round(x["visible"] / x["ok"], 4) if x["ok"] else None,
                        round(x["terse_correct"] / x["terse_n"], 4) if x["terse_n"] else None,
                        round(x["visible_correct"] / x["visible"], 4) if x["visible"] else None])

    def failed(x):
        bad = {k: v for k, v in x["status_counts"].items() if k != "succeeded"}
        return ", ".join(f"{v} {k}" for k, v in bad.items()) or "0"

    main = []
    for k in order:
        x = m[k]
        trap = "–" if x["trap"] is None else f"{100 * x['trap'] / x['n']:.1f}%"
        if x["visible"] is None:
            vis = "–"
        else:
            vis = f"{100 * x['visible'] / x['ok']:.0f}%" if x["ok"] else "n/a"
            vis += (f" · {100 * x['terse_correct'] / x['terse_n']:.1f}% "
                    f"({x['terse_correct']}/{x['terse_n']})" if x["terse_n"] else " · n/a")
        main.append(
            f"| `{x['config']}` | {x['task']} | {100 * x['accuracy']:.1f}% ({x['correct']:,}/{x['n']:,}) "
            f"| {trap} | {vis} | {x['think_median']:,.0f} / {x['think_p90']:,} / {x['think_max']:,} "
            f"| {x['thinking_tokens']:,} / {x['answer_tokens']:,} "
            f"| {money(x['batch_cost'])} | {money(x['std_cost'])} | {money(x['per_1k_correct'])} "
            f"| {fmt_duration(x['turnaround'])} | {x['truncated']} / {failed(x)} |")
    comp_rows = []
    for c in comps:
        mb = "no gain" if c["marginal_batch"] is None else money(c["marginal_batch"])
        ms = "no gain" if c["marginal_std"] is None else money(c["marginal_std"])
        comp_rows.append(
            f"| `{c['low']}` → `{c['high']}` | {c['task']} | +{c['w2r']} / −{c['r2w']} "
            f"| {c['net']:+d} | {money(c['d_cost_batch'])} | {mb} | {ms} |")

    spent_batch = sum(x["batch_cost"] for x in m.values())
    spent_sync = sum(x["sync_cost"] for x in m.values())
    models = {CONFIGS[c]["provider"]: prices[CONFIGS[c]["provider"]]["model"] for c in CONFIGS}
    summary = "\n".join([
        "# Does more thinking buy accuracy?",
        "",
        f"Generated {datetime.now().astimezone().isoformat(timespec='seconds')} from the raw "
        "per-request results in `raw/`. Models: "
        + ", ".join(f"`{v}`" for v in models.values()) + ".",
        "",
        "| Config | Task | Accuracy | Fell for trap | Visible working · accuracy when answer-only "
        "| Thinking tok / req (median / p90 / max) "
        "| Output tok: thinking / answer | Batch cost | Standard cost | $ per 1k correct (batch) "
        "| Batch turnaround | Truncated / failed |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
        *(main or ["| _no completed batches yet_ |" + " |" * 11]),
        "",
        "## Low → high, same model, same items",
        "",
        "| Step | Task | Flips: wrong→right / right→wrong | Net | Extra cost (batch) "
        "| $ per extra correct (batch) | $ per extra correct (standard) |",
        "|---|---|---|---|---|---|---|",
        *comp_rows,
        "",
        f"Total spend: {money(spent_batch, 2)} in batches (at batch prices) plus "
        f"{money(spent_sync, 2)} for the sync samples (at standard prices).",
        "",
        "## How to read this",
        "",
        "- **Accuracy** counts every item in the dataset; a failed, expired or unparseable "
        "response counts as wrong. Easy = ticket label matches; hard, harder and compute = the number on the "
        "final `ANSWER:` line matches the computed key (relative tolerance 1e-4, so `$0.05`, "
        "`0.050` and `0.05` all match).",
        "- **Tasks**: `easy` = 1,000 support tickets; `hard` = 200 one-step trap questions "
        "(bat and ball, lily pad, ...); `harder` = 100 multi-step trap questions (base rates, "
        "chained percentages, clock angles, ...), added after the sync sample showed `hard` "
        "at ceiling for most configs; `compute` = 100 questions needing long exact computation "
        "(constrained counting, days between dates, digit sums of large powers, ...), added when "
        "`harder` was at ceiling too. Compute items have no trap answer.",
        "- **Fell for trap** (hard and harder): share of items where the model gave the computed "
        "intuitive wrong answer (e.g. $0.10 for the ball). Wrong answers that are not the trap "
        "are neither correct nor trapped.",
        "- **Thinking / answer tokens** come from each provider's usage fields: Anthropic "
        "`usage.output_tokens_details.thinking_tokens`, OpenAI "
        "`usage.completion_tokens_details.reasoning_tokens`, Gemini "
        "`usage_metadata.thoughts_token_count`. Answer = billed output − thinking. Both are "
        "billed at the output rate. The per-request spread uses successful requests only.",
        "- **Batch / standard cost**: the same measured tokens priced at the batch and at the "
        "standard list price in `prices.yaml`. Standard cost is what the same requests would "
        "have cost synchronously, not a separate bill.",
        "- **$ per 1k correct** = batch cost ÷ correct answers × 1,000.",
        "- **Flips** compare the two settings item by item. **$ per extra correct** = "
        "(cost_high − cost_low) ÷ (correct_high − correct_low); \"no gain\" when the higher "
        "setting got no more right.",
        "- **Truncated** = the provider reported hitting the output cap "
        "(`max_tokens` / `length` / `MAX_TOKENS`); such responses are graded as returned.",
        "- **Batch turnaround** is provider creation time to provider end time. Batches were "
        "submitted back to back, not simultaneously; one run each.",
        "- **Visible working** (hard, harder, compute): their prompt asks for the `ANSWER:` line only, "
        "but models sometimes write their working in the reply anyway. A reply counts as "
        f"visible working when more than {VISIBLE_WORKING_CHARS} characters remain after "
        "removing its answer line; the rate is over successful replies. The accuracy after "
        "the dot is on the answer-only replies alone. So `haiku-off` means *no extended "
        "thinking*, not *no reasoning*: where its visible-working rate is high, the "
        "off→on step compares visible against hidden reasoning. Visible working is billed "
        "and counted as answer tokens, so costs are unaffected.",
        "- Each config was run once; sampling is left at provider defaults. Differences of a "
        "few items on the 200-item hard set or the 100-item harder and compute sets are within "
        "run-to-run noise.",
        "",
        "More: `details.md` (per-family accuracy, top thinking items, latency, checks), "
        "`results.csv` (for charts), `spot_check.md` (graded replies to read by eye).",
        "",
    ])
    (results / "summary.md").write_text(summary)

    # details.md
    d = ["# Details", ""]
    d += ["## Checks", "", "| Check | Result | Detail |", "|---|---|---|",
          *(f"| {a} | {b} | {c} |" for a, b, c in chk), ""]
    for task in NUMERIC_TASKS:
        fams = list(dict.fromkeys(r["family"] for x in m.values() if x["task"] == task
                                  for r in x["rows"]))
        if not fams:
            continue
        cfgs = [c for c in CONFIGS if (c, task) in m]
        traps = task in TRAP_TASKS
        d += [f"## {task.capitalize()} task: accuracy by family"
              + (" (trap answers in brackets)" if traps else ""), "",
              "| Family | " + " | ".join(f"`{c}`" for c in cfgs) + " |",
              "|---|" + "---|" * len(cfgs)]
        for fam in fams:
            cells = []
            for c in cfgs:
                rs = [r for r in m[(c, task)]["rows"] if r["family"] == fam]
                cells.append(f"{sum(r['correct'] for r in rs)}/{len(rs)}"
                             + (f" ({sum(bool(r['fell_for_trap']) for r in rs)})" if traps else ""))
            d.append(f"| {fam} | " + " | ".join(cells) + " |")
        d.append("")
    d += ["## Sync sample (side note)", "",
          "| Config | Task | Requests | Latency median / max | Actual cost (standard) |",
          "|---|---|---|---|---|"]
    for k in order:
        x = m[k]
        lat = "n/a" if x["lat_median"] is None else f"{x['lat_median']:.2f}s / {x['lat_max']:.2f}s"
        d.append(f"| `{x['config']}` | {x['task']} | {x['sync_n']} | {lat} | {money(x['sync_cost'])} |")
    d += ["", "## Batches", "", "| Config | Task | Batch id | Submitted | Ended | Turnaround | Statuses |",
          "|---|---|---|---|---|---|---|"]
    for k in order:
        x = m[k]
        d.append(f"| `{x['config']}` | {x['task']} | `{x['batch_id']}` | {x['submitted_at']} "
                 f"| {x['completed_at']} | {fmt_duration(x['turnaround'])} "
                 f"| {', '.join(f'{v} {s}' for s, v in x['status_counts'].items())} |")
    d += ["", "## Highest thinking burn (top 10 items per config x task)", ""]
    for k in order:
        x = m[k]
        if not x["thinking_tokens"]:
            continue
        d.append(f"**`{x['config']}` / {x['task']}**: " + ", ".join(
            f"{r['id']}{' (' + r['family'] + ')' if r.get('family') else ''} "
            f"{r['thinking_tokens']:,}{'' if r['correct'] else ' ✗'}" for r in x["top10"]))
        d.append("")
    d.append("✗ = graded wrong.")
    (results / "details.md").write_text("\n".join(d) + "\n")
    (results / "spot_check.md").write_text(spot_check(m))

    for a, b, c in chk:
        print(f"check: {a}: {b} ({c})")


if __name__ == "__main__":
    write_all(HERE / "results")
    print(f"wrote {HERE / 'results'}/summary.md, details.md, results.csv, spot_check.md")
