"""Build v2 results/summary.md, results.csv and requests.csv from the batch JSONL (see PLAN.md).

    python experiments/fable-probe/v2/report2.py

Per prompt, output tokens are averaged over its successful repeats. Fable / Opus is summarised as
the geometric mean of per-prompt ratios and as the ratio of totals, each with a 95% percentile
bootstrap interval from resampling prompts (10,000 resamples, seed 2026). checks/verify_totals2.py
recomputes the token and cost totals from the raw API usage and its verdict goes in the summary.
"""
import csv
import math
import random
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from probe2 import (CONFIGS, DEFAULTS, EFFORTS, ITEMS, MAX_TOKENS, RESULTS, STATE,  # noqa: E402
                    cost, load_json, price_for, probe_items, raw_path, read_jsonl)

BOOT = 10_000
BOOT_SEED = 2026
KINDS = ("all", "reasoning", "coding")
MORE, FEWER = 1.25, 0.8      # PLAN.md reading rule
# Changes made after the run, each disclosed in the summary.
DEVIATIONS = [
    "`k-bizdays`: one test assertion was removed after the run and every reply regraded. It "
    "expected 1 business day after Sunday 2026-12-27 to be Tuesday 2026-12-29, because the "
    "reference rolls a non-business start forward before counting. The spec doesn't say that, "
    "the buggy function in the prompt returns Monday, and 19 of 24 replies (both models, every "
    "effort) returned Monday. The other 7 assertions are unchanged. Token counts and ratios are "
    "not affected; only accuracy is.",
]


# --------------------------------------------------------------------------- helpers
def p90(v):
    v = sorted(v)
    return v[max(0, math.ceil(0.9 * len(v)) - 1)] if v else None


def wilson(k, n, z=1.96):
    if not n:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def seconds_between(a, b):
    if not a or not b:
        return None
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()


def fmt_dur(s):
    if s is None:
        return "n/a"
    s = int(round(s))
    return f"{s // 3600}h {s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m {s % 60:02d}s"


def n0(x):
    return "–" if x is None else f"{x:,.0f}"


def fx(x):
    return "–" if x is None else f"{x:.2f}×"


def ci(lo_hi):
    lo, hi = lo_hi
    return "–" if lo is None else f"{lo:.2f}–{hi:.2f}"


def verdict(lo_hi):
    lo, hi = lo_hi
    if lo is None:
        return "–"
    if lo > MORE:
        return "Fable more"
    if hi < FEWER:
        return "Fable fewer"
    if lo >= FEWER and hi <= MORE:
        return "about the same"
    return "not settled"


# --------------------------------------------------------------------------- collect
def collect() -> dict:
    state = load_json(STATE)
    items = {it["id"]: it for it in probe_items()}
    out = {}
    for config in CONFIGS:
        rows = read_jsonl(raw_path(config, "batch"))
        if not rows:
            continue
        ok = [r for r in rows if r["status"] == "succeeded"]
        price = price_for(config)["batch"]
        per_item = {}
        for r in ok:
            per_item.setdefault(r["item_id"], []).append(r["output_tokens"])
        cvs = [statistics.stdev(v) / statistics.mean(v) for v in per_item.values() if len(v) > 1]
        st = state.get(config, {})
        c = {
            "config": config, **CONFIGS[config], "rows": rows, "ok": ok,
            "n": len(rows), "succeeded": len(ok), "failed": len(rows) - len(ok),
            "refused": sum(r["refused"] for r in ok), "truncated": sum(r["truncated"] for r in ok),
            "no_thinking_field": sum(not r["thinking_field"] for r in ok),
            "in": sum(r["input_tokens"] for r in ok), "out": sum(r["output_tokens"] for r in ok),
            "thinking": sum(r["thinking_tokens"] for r in ok),
            "outs": [r["output_tokens"] for r in ok],
            "item_mean": {i: statistics.mean(v) for i, v in per_item.items()},
            "item_kind": {i: items[i]["kind"] for i in per_item},
            "correct": {k: sum(bool(r["correct"]) for r in rows if k == "all" or r["kind"] == k)
                        for k in KINDS},
            "runs": {k: sum(1 for r in rows if k == "all" or r["kind"] == k) for k in KINDS},
            "cv_median": statistics.median(cvs) if cvs else None,
            "batch_id": st.get("batch_id"), "final_status": st.get("final_status"),
            "counts": st.get("counts"),
            "turnaround_s": seconds_between(st.get("submitted_at"), st.get("completed_at")),
        }
        c["cost"] = cost(c["in"], c["out"], price)
        c["cost_per_right"] = c["cost"] / c["correct"]["all"] if c["correct"]["all"] else None
        out[config] = c
    return out


# --------------------------------------------------------------------------- paired ratios
def paired(cs, a, b, kind):
    """Per-prompt mean output of config a and b, prompts both have, restricted to kind."""
    A, B = cs[a]["item_mean"], cs[b]["item_mean"]
    ids = sorted(i for i in A.keys() & B.keys()
                 if kind == "all" or cs[a]["item_kind"][i] == kind)
    return [A[i] for i in ids], [B[i] for i in ids], ids


def stats(xs, ys):
    logs = [math.log(x / y) for x, y in zip(xs, ys)]
    return math.exp(statistics.mean(logs)), sum(xs) / sum(ys)


def bootstrap(xs, ys, seed):
    if len(xs) < 2:
        return (None, None), (None, None)
    rng = random.Random(seed)
    n = len(xs)
    logs = [math.log(x / y) for x, y in zip(xs, ys)]
    geo, tot = [], []
    for _ in range(BOOT):
        idx = [rng.randrange(n) for _ in range(n)]
        geo.append(math.exp(sum(logs[i] for i in idx) / n))
        tot.append(sum(xs[i] for i in idx) / sum(ys[i] for i in idx))
    q = lambda v: (sorted(v)[int(0.025 * BOOT)], sorted(v)[int(0.975 * BOOT) - 1])
    return q(geo), q(tot)


def compare(cs, a, b, seed):
    res = {}
    for k, kind in enumerate(KINDS):
        xs, ys, ids = paired(cs, a, b, kind)
        if not ids:
            res[kind] = None
            continue
        g, t = stats(xs, ys)
        gci, tci = bootstrap(xs, ys, seed + k)
        res[kind] = {"n": len(ids), "geo": g, "geo_ci": gci, "tot": t, "tot_ci": tci,
                     "biggest": max(ids, key=lambda i: abs(math.log(xs[ids.index(i)] / ys[ids.index(i)])))}
    return res


def sensitivity(cs, drop="k-bizdays") -> list[str]:
    """The comparisons again with the ambiguous task left out (not in PLAN.md; added after the
    run because that task drew the largest replies and had a test removed)."""
    trimmed = {k: {**c, "item_mean": {i: v for i, v in c["item_mean"].items() if i != drop}}
               for k, c in cs.items()}
    pairs = [(f"Fable {e} ÷ Opus {e}", f"fable-{e}", f"opus-{e}") for e in EFFORTS]
    pairs.append(("Defaults: Fable high ÷ Opus medium", "fable-high", "opus-medium"))
    L = [f"Check added after the run: the same comparisons with `{drop}` left out, since it "
         "drew the largest replies (up to 10,204 output tokens for Fable xhigh) and had a test "
         "removed. Readings that change are marked.", "",
         "| Comparison | All prompts | Reading | Coding | Reading |", "|---|---:|---|---:|---|"]
    for j, (label, f, o) in enumerate(pairs):
        if f not in cs or o not in cs:
            continue
        full, cut = compare(cs, f, o, 1000 * j), compare(trimmed, f, o, 1000 * j)
        cells = []
        for kind in ("all", "coding"):
            v0, v1 = verdict(full[kind]["geo_ci"]), verdict(cut[kind]["geo_ci"])
            cells += [f"{fx(cut[kind]['geo'])} ({ci(cut[kind]['geo_ci'])})",
                      v1 + ("" if v1 == v0 else f" (was {v0})")]
        L.append(f"| {label} | " + " | ".join(cells) + " |")
    return L + [""]


# --------------------------------------------------------------------------- summary
def build_summary(cs, verify_lines) -> str:
    items = probe_items()
    L = ["# Fable 5.2 vs Opus 5.5 token-use probe, v2", ""]
    if not cs:
        return "\n".join(L + ["No batch results yet. Run `probe2.py poll`."]) + "\n"
    total_cost = sum(c["cost"] for c in cs.values())
    n_req = sum(c["n"] for c in cs.values())
    L += [f"{len(cs)} configs × {len(items)} prompts × 3 repeats = {n_req:,} requests through the "
          f"Message Batches API, following [PLAN.md](../PLAN.md), which was written before the run. "
          f"Models `claude-fable-5-2` and `claude-opus-5-5` at `output_config.effort` low / "
          f"medium / high / xhigh, no `thinking` parameter, `max_tokens` {MAX_TOKENS:,}. "
          f"30 reasoning problems with keys checked two ways; 15 Python tasks graded by running "
          f"hidden tests. Output tokens are billed output, thinking included.", "",
          f"**Total batch cost: ${total_cost:.2f}.**", ""]
    bad = [c for c in cs.values() if c["failed"] or c["refused"] or c["truncated"]
           or c["no_thinking_field"]]
    if bad:
        def flags(c):
            parts = [(c["failed"], "failed"), (c["refused"], "refused"),
                     (c["truncated"], f"truncated at {MAX_TOKENS:,}"),
                     (c["no_thinking_field"], "without a thinking-token count")]
            return f"{c['config']}: " + ", ".join(f"{n} {w}" for n, w in parts if n)
        L += ["**Flags:** " + "; ".join(flags(c) for c in bad) + ". Refused, truncated and failed "
              "runs count as wrong; their billed tokens count in the totals.", ""]
    else:
        L += ["No failed, refused or truncated requests; every response reported its "
              "thinking-token count.", ""]

    # ---- 1. Fable / Opus
    pairs = [(f"Fable {e} ÷ Opus {e}", f"fable-{e}", f"opus-{e}") for e in EFFORTS]
    pairs.append(("**Defaults: Fable high ÷ Opus medium**", "fable-high", "opus-medium"))
    L += ["## Fable ÷ Opus output tokens per prompt", "",
          "Geometric mean of per-prompt ratios (a typical prompt) and ratio of totals (a bill), "
          "each with its 95% bootstrap interval. Reading rule from PLAN.md, applied to the "
          "geometric-mean interval: above 1.25 = Fable more, below 0.8 = Fable fewer, inside "
          "0.8–1.25 = about the same, otherwise not settled.", ""]
    for kind in KINDS:
        L += [f"**{kind.capitalize() if kind != 'all' else 'All 45 prompts'}**", "",
              "| Comparison | Per prompt (geo mean) | 95% interval | Totals | 95% interval | Reading |",
              "|---|---:|---:|---:|---:|---|"]
        for j, (label, f, o) in enumerate(pairs):
            if f not in cs or o not in cs:
                continue
            r = compare(cs, f, o, 1000 * j)[kind]
            if r:
                L.append(f"| {label} | {fx(r['geo'])} | {ci(r['geo_ci'])} | {fx(r['tot'])} | "
                         f"{ci(r['tot_ci'])} | {verdict(r['geo_ci'])} |")
        L.append("")

    # ---- 2. step-downs
    L += ["## Each step down in effort", "",
          "Lower effort ÷ higher effort, output tokens per prompt (below 1 = fewer tokens). "
          "Accuracy is the share of all runs correct.", "",
          "| Model | Step | Per prompt (geo mean) | 95% interval | Totals | 95% interval | Accuracy |",
          "|---|---|---:|---:|---:|---:|---|"]
    for fam, name in (("fable", "Fable 5.2"), ("opus", "Opus 5.5")):
        for j, (hi, lo) in enumerate((("xhigh", "high"), ("high", "medium"), ("medium", "low"))):
            a, b = f"{fam}-{lo}", f"{fam}-{hi}"
            if a in cs and b in cs:
                r = compare(cs, a, b, 5000 + 100 * j + (50 if fam == "opus" else 0))["all"]
                acc = lambda c: f"{100 * cs[c]['correct']['all'] / cs[c]['runs']['all']:.0f}%"
                L.append(f"| {name} | {hi} → {lo} | {fx(r['geo'])} | {ci(r['geo_ci'])} | "
                         f"{fx(r['tot'])} | {ci(r['tot_ci'])} | {acc(b)} → {acc(a)} |")
    L.append("")

    # ---- 3. per config
    L += ["## Per config", "",
          "| Config | Output / request: mean | median | p90 | max | Thinking / request | "
          "Accuracy (95% interval) | Reasoning | Coding | Batch cost | Cost per right answer | "
          "Run-to-run variation |",
          "|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|"]
    for c in cs.values():
        k, n = c["correct"]["all"], c["runs"]["all"]
        lo, hi = wilson(k, n)
        default = " (default)" if DEFAULTS[c["family"]] == c["effort"] else ""
        L.append(
            f"| {c['config']}{default} | {n0(statistics.mean(c['outs']) if c['outs'] else None)} | "
            f"{n0(statistics.median(c['outs']) if c['outs'] else None)} | {n0(p90(c['outs']))} | "
            f"{n0(max(c['outs']) if c['outs'] else None)} | "
            f"{n0(c['thinking'] / c['succeeded'] if c['succeeded'] else None)} | "
            f"{100 * k / n:.0f}% ({100 * lo:.0f}–{100 * hi:.0f}%) | "
            f"{c['correct']['reasoning']}/{c['runs']['reasoning']} | "
            f"{c['correct']['coding']}/{c['runs']['coding']} | ${c['cost']:.2f} | "
            + (f"${c['cost_per_right']:.4f}" if c["cost_per_right"] else "–")
            + f" | {'–' if c['cv_median'] is None else f'{100 * c['cv_median']:.0f}%'} |")
    L += ["", "Run-to-run variation is the median, over prompts, of the coefficient of variation "
          "of output tokens across the 3 repeats.", ""]

    # ---- 4. batches
    L += ["## Batches", "",
          "| Config | Batch id | Ended as | Succeeded | Errored | Expired | Canceled | Turnaround |",
          "|---|---|---|---:|---:|---:|---:|---|"]
    for c in cs.values():
        k = c["counts"] or {}
        L.append(f"| {c['config']} | `{c['batch_id']}` | {c['final_status']} | "
                 f"{k.get('succeeded', '–')} | {k.get('errored', '–')} | {k.get('expired', '–')} | "
                 f"{k.get('canceled', '–')} | {fmt_dur(c['turnaround_s'])} |")
    L += ["", "Turnaround is the API's `created_at` to `ended_at`.", ""]

    # ---- 5. prompts, check, limits
    L += ["## Prompts", "",
          f"The 45 prompts and their keys are in `{ITEMS.relative_to(HERE)}`; generators and tests in "
          "`reasoning2.py` and `coding2.py`.", "",
          "| Set | Prompts |", "|---|---|",
          "| Reasoning (30) | " + ", ".join(f"`{i['id']}`" for i in items if i["kind"] == "reasoning") + " |",
          "| Coding (15) | " + ", ".join(f"`{i['id']}`" for i in items if i["kind"] == "coding") + " |",
          "", "## Totals check", "",
          "`checks/verify_totals2.py`, recomputed from the raw API responses:", "",
          "```", *verify_lines, "```", "",
          "## Deviations from the plan", "",
          *(f"- {d}" for d in DEVIATIONS), "",
          *sensitivity(cs),
          "## Limits", "",
          "- Single-turn prompts written or generated for this probe: no long contexts, tool calls "
          "or multi-turn agent sessions, and no real team data.",
          "- 45 prompts × 3 repeats. Intervals reflect variation across these prompts, not across "
          "every kind of work.",
          "- Accuracy was at the ceiling (1,079 of 1,080 runs correct), so this measures token use "
          "and cost only. It cannot say whether Fable's extra tokens buy better answers on harder "
          "work, where Opus might fail.", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- csv
def write_csvs(cs):
    with (RESULTS / "results.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["config", "model", "effort", "requests", "succeeded", "refused", "truncated",
                    "correct", "input_tokens", "output_tokens", "thinking_tokens",
                    "output_mean", "output_median", "output_p90", "output_max",
                    "batch_cost_usd", "cost_per_right_usd", "cv_median", "turnaround_s", "batch_id"])
        for c in cs.values():
            o = c["outs"]
            w.writerow([c["config"], c["model"], c["effort"], c["n"], c["succeeded"], c["refused"],
                        c["truncated"], c["correct"]["all"], c["in"], c["out"], c["thinking"],
                        round(statistics.mean(o), 1) if o else "", statistics.median(o) if o else "",
                        p90(o), max(o) if o else "", round(c["cost"], 6),
                        round(c["cost_per_right"], 6) if c["cost_per_right"] else "",
                        round(c["cv_median"], 4) if c["cv_median"] is not None else "",
                        c["turnaround_s"], c["batch_id"]])
    with (RESULTS / "requests.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["config", "custom_id", "item_id", "rep", "kind", "family", "status",
                    "stop_reason", "input_tokens", "output_tokens", "thinking_tokens",
                    "answer_tokens", "expected", "parsed", "correct", "truncated", "detail"])
        for c in cs.values():
            for r in c["rows"]:
                w.writerow([c["config"], r["id"], r["item_id"], r["rep"], r["kind"],
                            r["item_family"], r["status"], r["stop_reason"], r["input_tokens"],
                            r["output_tokens"], r["thinking_tokens"], r["answer_tokens"],
                            r["expected"], r["parsed"], r["correct"], r["truncated"],
                            (r.get("detail") or "")[:200]])


def write_all():
    sys.path.insert(0, str(HERE / "checks"))
    import verify_totals2
    cs = collect()
    lines = verify_totals2.run(cs) if cs else []
    (RESULTS / "summary.md").write_text(build_summary(cs, lines))
    if cs:
        write_csvs(cs)


if __name__ == "__main__":
    write_all()
    print((RESULTS / "summary.md").read_text())
