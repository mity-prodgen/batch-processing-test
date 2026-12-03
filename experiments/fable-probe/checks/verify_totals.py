"""Recompute the probe's totals from the raw API responses and compare them with the report.

    python experiments/fable-probe/checks/verify_totals.py

Reads results/raw/<config>_batch.jsonl and takes token counts from each row's raw API
`usage` block (not from the harness's own fields), prices from prices.yaml, and the item list
from data/items.json. Checks, per config: 20 rows, no duplicate ids, the same ids as
items.json, thinking <= output on every row, batch request counts that match the rows, and
input / output / thinking token totals and batch cost equal to what probe_report computed.
Exit code 1 on any mismatch.
"""
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent
ROOT = PROBE.parents[1]
RAW = PROBE / "results" / "raw"
CONFIG_FAMILY = {"fable-low": "fable", "fable-medium": "fable", "fable-high": "fable",
                 "opus-low": "opus", "opus-medium": "opus", "opus-high": "opus"}


def usage_of(raw: dict | None) -> dict:
    raw = raw or {}
    msg = raw["result"].get("message", {}) if "result" in raw else raw
    return msg.get("usage") or {}


def recompute() -> dict:
    prices = yaml.safe_load((ROOT / "prices.yaml").read_text())
    state = json.loads((PROBE / "results" / "state.json").read_text())
    item_ids = sorted(i["id"] for i in json.loads((PROBE / "data" / "items.json").read_text())["items"])
    out = {}
    for config, fam in CONFIG_FAMILY.items():
        path = RAW / f"{config}_batch.jsonl"
        if not path.exists():
            continue
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        ids = [r["id"] for r in rows]
        tin = tout = tthink = 0
        bad_rows = []
        statuses = {}
        for r in rows:
            statuses[r["status"]] = statuses.get(r["status"], 0) + 1
            if r["status"] != "succeeded":
                continue
            u = usage_of(r["raw"])
            think = (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
            tin += u.get("input_tokens") or 0
            tout += u.get("output_tokens") or 0
            tthink += think
            if think > (u.get("output_tokens") or 0):
                bad_rows.append(r["id"])
        p = prices[f"anthropic-{fam}"]["batch"]
        counts = state.get(config, {}).get("counts") or {}
        out[config] = {
            "rows": len(rows), "unique": len(set(ids)), "ids_match": sorted(ids) == item_ids,
            "in": tin, "out": tout, "thinking": tthink,
            "cost": (tin * p["input"] + tout * p["output"]) / 1_000_000,
            "think_gt_out": bad_rows,
            "counts_match": all(counts.get(k, 0) == statuses.get(k, 0)
                                for k in ("succeeded", "errored", "expired", "canceled")),
        }
    return out


def run(cs: dict) -> list[str]:
    """cs: probe_report.collect() output. Returns report lines, and sets `run.ok`."""
    ref = recompute()
    lines, ok = [], True
    id_sets = set()
    for config, v in ref.items():
        c = cs.get(config, {})
        checks = {
            "20 rows": v["rows"] == 20,
            "no duplicate ids": v["unique"] == v["rows"],
            "ids = items.json": v["ids_match"],
            "thinking <= output": not v["think_gt_out"],
            "batch counts = rows": v["counts_match"],
            "input total": v["in"] == c.get("in"),
            "output total": v["out"] == c.get("out"),
            "thinking total": v["thinking"] == c.get("thinking", {}).get("sum"),
            "cost": abs(v["cost"] - c.get("cost", -1)) < 1e-9,
        }
        failed = [k for k, good in checks.items() if not good]
        ok &= not failed
        id_sets.add(v["ids_match"])
        lines.append(f"{config:<13} in {v['in']:>7,}  out {v['out']:>8,}  thinking {v['thinking']:>8,}  "
                     f"${v['cost']:.4f}  " + ("OK" if not failed else "MISMATCH: " + ", ".join(failed)))
    total = sum(v["cost"] for v in ref.values())
    report_total = sum(c["cost"] for c in cs.values())
    same_total = abs(total - report_total) < 1e-9
    ok &= same_total and len(ref) == len(cs)
    lines.append(f"{'all':<13} {sum(v['rows'] for v in ref.values())} rows, "
                 f"total ${total:.4f} vs report ${report_total:.4f}: "
                 + ("OK" if same_total else "MISMATCH"))
    lines.append("RESULT: " + ("PASS" if ok else "FAIL"))
    run.ok = ok
    return lines


if __name__ == "__main__":
    sys.path.insert(0, str(PROBE))
    import probe_report
    for line in run(probe_report.collect()):
        print(line)
    sys.exit(0 if run.ok else 1)
