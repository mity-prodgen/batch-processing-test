"""Independent recompute of the report: read every raw batch file directly (no harness code),
pull token counts from each provider's own usage object, price them from prices.yaml and
compare with results.csv. Also checks that each batch file holds exactly its dataset's ids,
once each, that no sync rows are mixed in, and that batch ids are distinct. No API calls.
Needs results/raw/, which is not in git (rerun the experiment to recreate it).

    python experiments/thinking/checks/verify_totals.py [path/to/results]
"""
import csv, json, sys
from pathlib import Path
import yaml
R = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "results"
ROOT = R.parents[2]
prices = yaml.safe_load((ROOT / "prices.yaml").read_text())
datasets = {"easy": ROOT / "data/tickets.jsonl", "hard": R.parent / "data/hard.jsonl",
            "harder": R.parent / "data/harder.jsonl", "compute": R.parent / "data/compute.jsonl"}
want_ids = {t: [json.loads(l)["id"] for l in p.read_text().splitlines() if l.strip()] for t, p in datasets.items()}
def usage(prov, raw):
    if prov == "anthropic":
        u = raw["usage"]; return u["input_tokens"], u["output_tokens"], (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
    if prov == "openai":
        u = raw["usage"]; return u["prompt_tokens"], u["completion_tokens"], (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
    u = raw["usage_metadata"]; th = u.get("thoughts_token_count", 0)
    return u["prompt_token_count"], u.get("candidates_token_count", 0) + th, th
csvrows = {(r["config"], r["task"]): r for r in csv.DictReader(open(R / "results.csv"))}
state = json.loads((R / "state.json").read_text())
problems, grand = [], 0.0
for f in sorted((R / "raw").glob("*/*_batch.jsonl")):
    config, task = f.parent.name, f.name.split("_")[0]
    rows = [json.loads(l) for l in f.read_text().splitlines()]
    prov = rows[0]["provider"]; price = prices[prov]["batch"]
    ids = [r["id"] for r in rows]
    if sorted(ids) != sorted(want_ids[task]) or len(set(ids)) != len(ids):
        problems.append(f"{config}/{task}: id set differs from dataset")
    if any(r["mode"] != "batch" for r in rows): problems.append(f"{config}/{task}: non-batch rows")
    i = o = t = 0
    for r in rows:
        if r["status"] == "succeeded":
            a, b, c = usage(prov, r["raw"]); i += a; o += b; t += c
    cost = i / 1e6 * price["input"] + o / 1e6 * price["output"]
    grand += cost
    correct = sum(r["correct"] for r in rows)
    c = csvrows.get((config, task))
    if not c: problems.append(f"{config}/{task}: missing from results.csv"); continue
    if abs(float(c["cost"]) - cost) > 1e-6: problems.append(f"{config}/{task}: cost {c['cost']} vs {cost:.6f}")
    if int(c["thinking_tokens_total"]) != t: problems.append(f"{config}/{task}: thinking {c['thinking_tokens_total']} vs {t}")
    if int(c["correct"]) != correct or int(c["n"]) != len(rows): problems.append(f"{config}/{task}: correct/n mismatch")
print(f"{len(list((R / 'raw').glob('*/*_batch.jsonl')))} batch files; recomputed batch total ${grand:.4f}")
bids = [s["batch_id"] for s in state.values()]
print(f"state: {len(state)} submitted, {len(set(bids))} distinct batch ids, {sum(s['status'] == 'done' for s in state.values())} done")
print("problems:", problems or "none")
