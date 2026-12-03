"""Recompute the v2 totals from the raw API responses and compare them with the report.

    python experiments/fable-probe/v2/checks/verify_totals2.py

Reads results/raw/<config>_batch.jsonl, takes token counts from each row's raw API `usage` block,
prices from prices.yaml, and the prompt list and repeat count from data/items.json and
results/state.json. Per config: one row per (prompt, repeat) and no duplicates, thinking <=
output on every row, batch counts that match the rows, and input / output / thinking totals,
cost and number correct equal to the report's. Exit code 1 on any mismatch.
"""
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
V2 = HERE.parent
ROOT = V2.parents[2]
RAW = V2 / "results" / "raw"


def usage_of(raw):
    raw = raw or {}
    msg = raw["result"].get("message", {}) if "result" in raw else raw
    return msg.get("usage") or {}


def recompute() -> dict:
    prices = yaml.safe_load((ROOT / "prices.yaml").read_text())
    state = json.loads((V2 / "results" / "state.json").read_text())
    item_ids = [i["id"] for i in json.loads((V2 / "data" / "items.json").read_text())["items"]]
    out = {}
    for config, st in state.items():
        path = RAW / f"{config}_batch.jsonl"
        if not path.exists():
            continue
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        reps = st.get("repeats", 3)
        expected = sorted(f"{i}__{r}" for r in range(1, reps + 1) for i in item_ids)
        tin = tout = tthink = 0
        statuses, bad = {}, []
        for r in rows:
            statuses[r["status"]] = statuses.get(r["status"], 0) + 1
            if r["status"] != "succeeded":
                continue
            u = usage_of(r["raw"])
            th = (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
            tin += u.get("input_tokens") or 0
            tout += u.get("output_tokens") or 0
            tthink += th
            if th > (u.get("output_tokens") or 0):
                bad.append(r["id"])
        p = prices[f"anthropic-{st['family']}"]["batch"]
        counts = st.get("counts") or {}
        out[config] = {
            "rows": len(rows), "ids_ok": sorted(r["id"] for r in rows) == expected,
            "in": tin, "out": tout, "thinking": tthink,
            "cost": (tin * p["input"] + tout * p["output"]) / 1_000_000,
            "correct": sum(bool(r.get("correct")) for r in rows),
            "think_gt_out": bad,
            "counts_ok": all(counts.get(k, 0) == statuses.get(k, 0)
                             for k in ("succeeded", "errored", "expired", "canceled")),
        }
    return out


def run(cs: dict) -> list[str]:
    ref = recompute()
    lines, ok = [], True
    for config, v in ref.items():
        c = cs.get(config, {})
        checks = {
            "one row per prompt x repeat": v["ids_ok"],
            "thinking <= output": not v["think_gt_out"],
            "batch counts = rows": v["counts_ok"],
            "input": v["in"] == c.get("in"), "output": v["out"] == c.get("out"),
            "thinking": v["thinking"] == c.get("thinking"),
            "cost": abs(v["cost"] - c.get("cost", -1)) < 1e-9,
            "correct": v["correct"] == c.get("correct", {}).get("all"),
        }
        failed = [k for k, good in checks.items() if not good]
        ok &= not failed
        lines.append(f"{config:<13} {v['rows']:>4} rows  in {v['in']:>8,}  out {v['out']:>10,}  "
                     f"thinking {v['thinking']:>10,}  ${v['cost']:.4f}  "
                     + ("OK" if not failed else "MISMATCH: " + ", ".join(failed)))
    total = sum(v["cost"] for v in ref.values())
    rep_total = sum(c["cost"] for c in cs.values())
    same_total = abs(total - rep_total) < 1e-9 and len(ref) == len(cs)
    ok &= same_total
    lines.append(f"{'all':<13} {sum(v['rows'] for v in ref.values()):>4} rows, total ${total:.4f} "
                 f"vs report ${rep_total:.4f}: " + ("OK" if same_total else "MISMATCH"))
    lines.append("RESULT: " + ("PASS" if ok else "FAIL"))
    run.ok = ok
    return lines


if __name__ == "__main__":
    sys.path.insert(0, str(V2))
    import report2
    for line in run(report2.collect()):
        print(line)
    sys.exit(0 if run.ok else 1)
