"""Recompute every arm's totals from the raw JSONL, independently of arms.py / summarize.py.

    python experiments/caching/checks/verify_totals.py [results_dir]

Reads results/raw/<provider>/<arm>_batch.jsonl, takes token counts from each row's raw
provider response (not the harness's parsed fields), prices them from prices.yaml, and
compares with results/results.csv. Also checks: each arm holds the 1,000 dataset ids once
each; batch ids are distinct; provider request counts match the rows; Anthropic's three
input fields add up and its write breakdown matches the write total; Gemini cached <=
prompt; control arms have no cache reads; the cached arms used the TTL they asked for.
Exit code 1 on any mismatch. No API calls.
"""
import csv
import json
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
ROOT = EXP.parents[1]
R = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else EXP / "results"
P = yaml.safe_load((ROOT / "prices.yaml").read_text())
IDS = sorted(json.loads(l)["id"] for l in (ROOT / "data/tickets.jsonl").read_text().splitlines() if l.strip())
EXPECT_TTL = {"cache-5m": "5m", "cache-1h": "1h", "prewarm-1h": "1h"}


def usage(prov, raw):
    """-> uncached input, cache read, write 5m, write 1h, other write, output, total input"""
    if prov == "anthropic":
        u = (raw["result"]["message"] if "result" in raw else raw)["usage"]
        cc = u.get("cache_creation") or {}
        w = u.get("cache_creation_input_tokens") or 0
        w5, w1 = cc.get("ephemeral_5m_input_tokens") or 0, cc.get("ephemeral_1h_input_tokens") or 0
        if w and not (w5 or w1):
            w5 = w
        if w != w5 + w1:
            raise ValueError(f"cache_creation breakdown {w5}+{w1} != {w}")
        r, i = u.get("cache_read_input_tokens") or 0, u["input_tokens"]
        return i, r, w5, w1, 0, u["output_tokens"], i + r + w
    if prov == "openai":
        u = raw["usage"]
        d = u.get("prompt_tokens_details") or {}
        r, w = d.get("cached_tokens") or 0, d.get("cache_write_tokens") or 0
        return u["prompt_tokens"] - r - w, r, 0, 0, w, u["completion_tokens"], u["prompt_tokens"]
    u = raw.get("usageMetadata") or raw.get("usage_metadata")
    g = lambda a, b: u.get(a) or u.get(b) or 0
    tot, r = g("promptTokenCount", "prompt_token_count"), g("cachedContentTokenCount", "cached_content_token_count")
    if r > tot:
        raise ValueError(f"cached {r} > prompt {tot}")
    return tot - r, r, 0, 0, 0, g("candidatesTokenCount", "candidates_token_count") + \
        g("thoughtsTokenCount", "thoughts_token_count"), tot


def price(prov, t, scheme="promo"):
    base = P["gemini-2027"] if (prov == "gemini" and scheme == "2027") else P[prov]
    cache = (P["gemini-2027"]["cache"] if (prov == "gemini" and scheme == "2027") else P["cache"][prov])["batch"]
    i, r, w5, w1, w, o, _ = t
    usd = (i + w) * base["batch"]["input"] + r * cache["read"] + o * base["batch"]["output"]
    if prov == "anthropic":
        usd += w5 * cache["write_5m"] + w1 * cache["write_1h"]
    return usd / 1e6


def main() -> int:
    state = json.loads((R / "state.json").read_text())
    csvrows = {(r["provider"], r["arm"]): r for r in csv.DictReader(open(R / "results.csv"))}
    problems, grand, grand27 = [], 0.0, 0.0
    files = sorted((R / "raw").glob("*/*_batch.jsonl"))
    for f in files:
        prov, arm = f.parent.name, f.name[: -len("_batch.jsonl")]
        rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
        tag = f"{prov}/{arm}"
        ids = [r["id"] for r in rows]
        if sorted(ids) != IDS:
            problems.append(f"{tag}: id set differs from the dataset ({len(ids)} rows, {len(set(ids))} distinct)")
        if any(r["mode"] != "batch" for r in rows):
            problems.append(f"{tag}: non-batch rows")
        tot = [0] * 7
        statuses = {}
        for r in rows:
            statuses[r["status"]] = statuses.get(r["status"], 0) + 1
            if r["status"] != "succeeded":
                continue
            try:
                t = usage(prov, r["raw"])
            except (KeyError, ValueError) as e:
                problems.append(f"{tag} {r['id']}: {e}")
                continue
            if prov == "anthropic" and arm in EXPECT_TTL:
                want = EXPECT_TTL[arm]
                if (t[2] if want == "1h" else t[3]):
                    problems.append(f"{tag} {r['id']}: cache written with the wrong TTL")
            tot = [a + b for a, b in zip(tot, t)]
        cost = price(prov, tot)
        cost27 = price(prov, tot, "2027")
        grand += cost
        grand27 += cost27
        if arm == "control" and tot[1]:
            problems.append(f"{tag}: control arm has {tot[1]} cache-read tokens")
        c = csvrows.get((prov, arm))
        if not c:
            problems.append(f"{tag}: missing from results.csv")
            continue
        names = ["input_uncached", "cache_read", "cache_write_5m", "cache_write_1h",
                 "cache_write", "output", "input_total"]
        for n, v in zip(names, tot):
            want = v if n != "cache_write" else v + tot[2] + tot[3] if prov == "anthropic" else v
            if int(c[n]) != want:
                problems.append(f"{tag}: {n} {c[n]} in csv vs {want} recomputed")
        if abs(float(c["batch_cost"]) - cost) > 1e-7:
            problems.append(f"{tag}: batch cost {c['batch_cost']} vs {cost:.8f}")
        if abs(float(c["batch_cost_2027"]) - cost27) > 1e-7:
            problems.append(f"{tag}: 2027 cost {c['batch_cost_2027']} vs {cost27:.8f}")
        b = (state.get("batches") or {}).get(tag, {})
        if c["batch_id"] != b.get("batch_id"):
            problems.append(f"{tag}: batch id in csv differs from state.json")
        counts = b.get("counts") or {}
        n_ok = counts.get("succeeded", counts.get("completed", counts.get("successfulCount",
                                                                             counts.get("successful_count"))))
        if n_ok is not None and int(n_ok) != statuses.get("succeeded", 0):
            problems.append(f"{tag}: provider says {n_ok} succeeded, rows have {statuses.get('succeeded', 0)}")
        print(f"{tag:<22} {len(rows):>5} rows  in {tot[6]:>10,}  read {tot[1]:>10,}  "
              f"write {tot[2] + tot[3] + tot[4]:>9,}  out {tot[5]:>7,}  ${cost:.4f}"
              + (f"  (2027 ${cost27:.4f})" if prov == "gemini" else ""))
    bids = [b["batch_id"] for b in (state.get("batches") or {}).values()]
    if len(bids) != len(set(bids)):
        problems.append("duplicate batch ids in state.json")
    print(f"\n{len(files)} batch files; recomputed batch total ${grand:.4f} "
          f"(Gemini at 2027 rates: ${grand27:.4f}); {len(set(bids))} distinct batch ids")
    print("problems:", "none" if not problems else "")
    for p in problems:
        print("  " + p)
    print("RESULT:", "PASS" if not problems else "FAIL")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
