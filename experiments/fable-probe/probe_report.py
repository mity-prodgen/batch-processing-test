"""Build results/summary.md, results/results.csv and results/requests.csv from the batch JSONL.

    python experiments/fable-probe/probe_report.py

Every number comes from results/raw/<config>_batch.jsonl (the enriched per-request rows that
`probe.py poll` writes) plus prices.yaml and results/state.json. checks/verify_totals.py
recomputes the token and cost totals straight from the raw API responses in the same files
and its verdict is written into the summary.
"""
import csv
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from probe import (CONFIGS, DEFAULTS, ITEMS, MAX_TOKENS, RESULTS, STATE, TASK_SETS,  # noqa: E402
                   cost, load_json, price_for, probe_items, raw_path, read_jsonl)

EFFORTS = ("low", "medium", "high")


# --------------------------------------------------------------------------- stats
def p90(values: list[int]) -> int:
    """Nearest-rank 90th percentile (with 5 values this is the maximum)."""
    v = sorted(values)
    return v[max(0, math.ceil(0.9 * len(v)) - 1)] if v else 0


def dist(values: list[int]) -> dict:
    if not values:
        return {"n": 0, "median": None, "p90": None, "max": None, "mean": None, "sum": 0}
    return {"n": len(values), "median": statistics.median(values), "p90": p90(values),
            "max": max(values), "mean": statistics.mean(values), "sum": sum(values)}


def seconds_between(a: str | None, b: str | None) -> float | None:
    if not a or not b:
        return None
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()


def fmt_dur(s: float | None) -> str:
    if s is None:
        return "n/a"
    s = int(round(s))
    return f"{s // 3600}h {s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m {s % 60:02d}s"


def n0(x) -> str:
    return "–" if x is None else f"{x:,.0f}"


def pct_change(new: float, old: float) -> str:
    return "–" if not old else f"{100 * (new - old) / old:+.0f}%"


def ratio(a: float, b: float) -> str:
    return "–" if not b else f"{a / b:.2f}×"


# --------------------------------------------------------------------------- collect
def collect() -> dict:
    state = load_json(STATE)
    out = {}
    for config in CONFIGS:
        rows = read_jsonl(raw_path(config, "batch"))
        if not rows:
            continue
        ok = [r for r in rows if r["status"] == "succeeded"]
        price = price_for(config)["batch"]
        in_tok = sum(r["input_tokens"] for r in ok)
        out_tok = sum(r["output_tokens"] for r in ok)
        st = state.get(config, {})
        c = {
            "config": config, **CONFIGS[config], "rows": rows, "ok": ok,
            "n": len(rows), "succeeded": len(ok),
            "failed": len(rows) - len(ok),
            "refused": sum(r["refused"] for r in ok),
            "truncated": sum(r["truncated"] for r in ok),
            "no_thinking_field": sum(not r["thinking_field"] for r in ok),
            "correct": sum(bool(r["correct"]) for r in rows),
            "in": in_tok, "out": out_tok,
            "thinking": dist([r["thinking_tokens"] for r in ok]),
            "output": dist([r["output_tokens"] for r in ok]),
            "answer": dist([r["answer_tokens"] for r in ok]),
            "by_task": {t: dist([r["thinking_tokens"] for r in ok if r["task"] == t])
                        for t in TASK_SETS},
            "by_task_out": {t: sum(r["output_tokens"] for r in ok if r["task"] == t)
                            for t in TASK_SETS},
            "correct_by_task": {t: sum(bool(r["correct"]) for r in rows if r["task"] == t)
                                for t in TASK_SETS},
            "cost": cost(in_tok, out_tok, price),
            "batch_id": st.get("batch_id"), "final_status": st.get("final_status"),
            "counts": st.get("counts"),
            "turnaround_s": seconds_between(st.get("submitted_at"), st.get("completed_at")),
            "completed_at_source": st.get("completed_at_source"),
        }
        c["cost_per_right"] = c["cost"] / c["correct"] if c["correct"] else None
        out[config] = c
    return out


# --------------------------------------------------------------------------- summary
def build_summary(cs: dict, verify_lines: list[str]) -> str:
    items = probe_items()
    L = ["# Fable 5.2 vs Opus 5.5 token-use probe", ""]
    if not cs:
        return "\n".join(L + ["No batch results yet. Run `probe.py poll`."]) + "\n"
    total_cost = sum(c["cost"] for c in cs.values())
    L += [
        f"{len(cs)} configs × {len(items)} prompts = {sum(c['n'] for c in cs.values())} requests "
        f"through the Message Batches API. Models `claude-fable-5-2` and `claude-opus-5-5`, "
        f"`output_config.effort` low / medium / high, no `thinking` parameter (thinking can't be "
        f"turned off on either model), `max_tokens` {MAX_TOKENS:,}. Costs use the batch prices in "
        f"`prices.yaml` (Fable $4 / $20, Opus $2 / $10 per million input / output tokens). "
        f"Thinking tokens are `usage.output_tokens_details.thinking_tokens`; they are billed as "
        f"output and included in the output counts.",
        "",
        f"**Total batch cost: ${total_cost:.2f}.**",
        "",
    ]
    bad = [c for c in cs.values() if c["failed"] or c["refused"] or c["truncated"]
           or c["no_thinking_field"]]
    if bad:
        def flags(c):
            parts = [(c["failed"], "failed"), (c["refused"], "refused"),
                     (c["truncated"], f"truncated at {MAX_TOKENS:,}"),
                     (c["no_thinking_field"], "without a thinking-token count (counted as 0)")]
            return f"{c['config']}: " + ", ".join(f"{n} {what}" for n, what in parts if n)
        L += ["**Flags:** " + "; ".join(flags(c) for c in bad), ""]
    else:
        L += ["No failed, refused or truncated requests; every response reported its "
              "thinking-token count.", ""]

    # ---- 1. thinking tokens per request
    L += ["## Thinking tokens per request", "",
          "| Config | Effort | Median | p90 | Max | Mean | Total | Mean output tokens |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for c in cs.values():
        d = c["thinking"]
        default = " (default)" if DEFAULTS[c["family"]] == c["effort"] else ""
        L.append(f"| {c['config']} | {c['effort']}{default} | {n0(d['median'])} | {n0(d['p90'])} | "
                 f"{n0(d['max'])} | {n0(d['mean'])} | {n0(d['sum'])} | {n0(c['output']['mean'])} |")
    L += ["", "Per task set (median / p90 / max). Each cell is 5 requests, so p90 equals the max.", "",
          "| Config | " + " | ".join(TASK_SETS.values()) + " |",
          "|---|" + "---:|" * len(TASK_SETS)]
    for c in cs.values():
        cells = [f"{n0(d['median'])} / {n0(d['p90'])} / {n0(d['max'])}"
                 for d in c["by_task"].values()]
        L.append(f"| {c['config']} | " + " | ".join(cells) + " |")
    L.append("")

    # ---- 2. Fable / Opus ratios
    L += ["## Fable ÷ Opus at each effort level", "",
          "Ratios of totals over the same 20 prompts. Cost ratio uses each model's own price, "
          "so it is about 2× the token ratio.", "",
          "The last column repeats the thinking ratio with the one prompt whose two counts differ "
          "most left out, to show how much a single prompt drives the total.", "",
          "| Comparison | Thinking tokens | Output tokens | Mean thinking / request | Cost "
          "| Thinking, biggest-gap prompt left out |",
          "|---|---:|---:|---:|---:|---|"]
    pairs = [(f"Fable {e} ÷ Opus {e}", f"fable-{e}", f"opus-{e}") for e in EFFORTS]
    pairs.append(("**Defaults: Fable high ÷ Opus medium**", "fable-high", "opus-medium"))
    for label, f, o in pairs:
        if f in cs and o in cs:
            F, O = cs[f], cs[o]
            ft = {r["id"]: r["thinking_tokens"] for r in F["ok"]}
            ot = {r["id"]: r["thinking_tokens"] for r in O["ok"]}
            common = ft.keys() & ot.keys()
            gap = max(common, key=lambda i: abs(ft[i] - ot[i])) if common else None
            loo = "–" if gap is None else (
                f"{ratio(sum(ft[i] for i in common if i != gap), sum(ot[i] for i in common if i != gap))}"
                f" (without `{gap}`: {ft[gap]:,} vs {ot[gap]:,})")
            L.append(f"| {label} | {ratio(F['thinking']['sum'], O['thinking']['sum'])} | "
                     f"{ratio(F['out'], O['out'])} | {n0(F['thinking']['mean'])} vs "
                     f"{n0(O['thinking']['mean'])} | {ratio(F['cost'], O['cost'])} | {loo} |")
    L += ["", "Thinking-token ratio by task set:", "",
          "| Comparison | " + " | ".join(TASK_SETS.values()) + " |",
          "|---|" + "---:|" * len(TASK_SETS)]
    for label, f, o in pairs:
        if f in cs and o in cs:
            L.append(f"| {label} | " + " | ".join(
                ratio(cs[f]["by_task"][t]["sum"], cs[o]["by_task"][t]["sum"]) for t in TASK_SETS)
                + " |")
    L.append("")

    # ---- 3. step-downs
    L += ["## Effect of each step down in effort", "",
          "Change in total tokens over the 20 prompts (negative = fewer).", "",
          "| Model | Step | Thinking tokens | Output tokens | Correct |",
          "|---|---|---:|---:|---:|"]
    for fam, name in (("fable", "Fable 5.2"), ("opus", "Opus 5.5")):
        for hi, lo in (("high", "medium"), ("medium", "low"), ("high", "low")):
            a, b = cs.get(f"{fam}-{hi}"), cs.get(f"{fam}-{lo}")
            if a and b:
                L.append(f"| {name} | {hi} → {lo} | {pct_change(b['thinking']['sum'], a['thinking']['sum'])} "
                         f"| {pct_change(b['out'], a['out'])} | {a['correct']} → {b['correct']} |")
    L.append("")

    # ---- 4. accuracy and cost
    L += ["## Accuracy and cost", "",
          "Refused, failed and truncated requests count as wrong.", "",
          "| Config | Correct | " + " | ".join(TASK_SETS.values())
          + " | Input tokens | Output tokens | Batch cost | Cost per right answer |",
          "|---|---:|" + "---:|" * len(TASK_SETS) + "---:|---:|---:|---:|"]
    for c in cs.values():
        L.append(f"| {c['config']} | {c['correct']}/{c['n']} | "
                 + " | ".join(f"{c['correct_by_task'][t]}/5" for t in TASK_SETS)
                 + f" | {c['in']:,} | {c['out']:,} | ${c['cost']:.4f} | "
                 + (f"${c['cost_per_right']:.4f}" if c["cost_per_right"] else "–") + " |")
    L += [f"| **Total** | {sum(c['correct'] for c in cs.values())}/"
          f"{sum(c['n'] for c in cs.values())} |" + " |" * len(TASK_SETS)
          + f" {sum(c['in'] for c in cs.values()):,} | {sum(c['out'] for c in cs.values()):,} | "
          f"**${total_cost:.4f}** | |", ""]

    # ---- 5. batches
    L += ["## Batches", "",
          "| Config | Batch id | Ended as | Succeeded | Errored | Expired | Canceled | Turnaround |",
          "|---|---|---|---:|---:|---:|---:|---|"]
    for c in cs.values():
        k = c["counts"] or {}
        L.append(f"| {c['config']} | `{c['batch_id']}` | {c['final_status']} | "
                 f"{k.get('succeeded', '–')} | {k.get('errored', '–')} | {k.get('expired', '–')} | "
                 f"{k.get('canceled', '–')} | {fmt_dur(c['turnaround_s'])} |")
    srcs = {c["completed_at_source"] for c in cs.values()}
    L += ["", "Turnaround is the API's `created_at` to `ended_at`"
          + ("" if srcs == {"provider"} else " (local clock where the API gave no end time)")
          + ".", ""]

    # ---- 6. items + verification
    L += ["## The 20 prompts", "",
          f"Same items for every config, recorded in `{ITEMS.relative_to(HERE)}` (seeded pick, "
          "5 per task set, each from a different family or ticket label).", "",
          "| Task set | Items |", "|---|---|"]
    for t, name in TASK_SETS.items():
        L.append(f"| {name} | " + ", ".join(f"`{it['id']}` ({it['family']})"
                                            for it in items if it["task"] == t) + " |")
    L += ["", "## Totals check", "", "`checks/verify_totals.py`, recomputed from the raw API "
          "responses in `results/raw/*_batch.jsonl`:", "", "```", *verify_lines, "```", "",
          "## Limits", "",
          "- 20 short single-turn prompts per config: enough to see a large gap between the "
          "models, not a small one, and nothing about long agent or coding sessions.",
          "- One run per config; no repeats, so run-to-run variation isn't measured.", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- csv
def write_csvs(cs: dict) -> None:
    with (RESULTS / "results.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["config", "model", "effort", "requests", "succeeded", "refused", "truncated",
                    "correct", "thinking_median", "thinking_p90", "thinking_max", "thinking_mean",
                    "thinking_total", "input_tokens", "output_tokens", "batch_cost_usd",
                    "cost_per_right_usd", "turnaround_s", "batch_id"])
        for c in cs.values():
            d = c["thinking"]
            w.writerow([c["config"], c["model"], c["effort"], c["n"], c["succeeded"],
                        c["refused"], c["truncated"], c["correct"], d["median"], d["p90"],
                        d["max"], round(d["mean"], 1), d["sum"], c["in"], c["out"],
                        round(c["cost"], 6),
                        round(c["cost_per_right"], 6) if c["cost_per_right"] else "",
                        c["turnaround_s"], c["batch_id"]])
    with (RESULTS / "requests.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["config", "id", "task_set", "family", "status", "stop_reason",
                    "input_tokens", "output_tokens", "thinking_tokens", "answer_tokens",
                    "expected", "parsed", "correct", "truncated", "visible_working"])
        for c in cs.values():
            for r in c["rows"]:
                w.writerow([c["config"], r["id"], r["task_set"], r["item_family"], r["status"],
                            r["stop_reason"], r["input_tokens"], r["output_tokens"],
                            r["thinking_tokens"], r["answer_tokens"], r["expected"], r["parsed"],
                            r["correct"], r["truncated"], r["visible_working"]])


def write_all() -> None:
    sys.path.insert(0, str(HERE / "checks"))
    import verify_totals
    cs = collect()
    verify_lines = verify_totals.run(cs) if cs else []
    (RESULTS / "summary.md").write_text(build_summary(cs, verify_lines))
    if cs:
        write_csvs(cs)


if __name__ == "__main__":
    write_all()
    print((RESULTS / "summary.md").read_text())
