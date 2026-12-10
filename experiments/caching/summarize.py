"""Build results/summary.md and results/results.csv from the raw JSONL and prices.yaml.

    python experiments/caching/summarize.py [results_dir]

Every cost here is computed from provider-reported usage times list prices. None of it
is a billed amount; summary.md has a section for the billed amounts from each dashboard.
"""
import csv
import io
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from arms import ARMS, MIN_CACHEABLE, SYSTEM_PROMPT  # noqa: E402
from costing import cost, load_prices, rates, uncached_cost  # noqa: E402

KEYS = ("input_uncached", "cache_read", "cache_write_5m", "cache_write_1h", "cache_write",
        "input_total", "output")
PROV_NAME = {"anthropic": "Anthropic (`claude-haiku-4-5`)", "openai": "OpenAI (`gpt-5.4-mini`)",
             "gemini": "Gemini (`gemini-3.8-flash`)"}


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def tsum(rows) -> dict:
    return {k: sum(r.get(k) or 0 for r in rows) for k in KEYS}


def dur(a, b) -> str:
    if not (a and b):
        return "n/a"
    s = int((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())
    return f"{s // 3600}h {s % 3600 // 60:02d}m {s % 60:02d}s" if s >= 3600 else f"{s // 60}m {s % 60:02d}s"


def prefix_tokens(prov: str, arm_rows: dict) -> tuple[float | None, str]:
    """Tokens in the shared prefix, from usage. Exact for Anthropic (read + write on a
    request that touched the cache) and Gemini (size of the explicit cache); approximate
    for OpenAI, which reports neither."""
    if prov == "anthropic":
        vals = [r["cache_read"] + r["cache_write"] for rows in arm_rows.values() for r in rows
                if r["status"] == "succeeded" and (r["cache_read"] or r["cache_write"])]
        return (statistics.mode(vals), "exact: cache read + write") if vals else (None, "n/a")
    if prov == "gemini":
        vals = [r["cache_read"] for r in arm_rows.get("explicit", []) if r["status"] == "succeeded"]
        if vals and max(vals):
            return max(vals), "exact: explicit cache size"
    root = HERE.parents[1]
    first = {r["id"]: r["input_tokens"] for r in read_jsonl(root / "results" / f"{prov}_batch.jsonl")
             if r["status"] == "succeeded"}
    ctrl = [r for r in arm_rows.get("control", []) if r["status"] == "succeeded" and r["id"] in first]
    if not ctrl:
        return None, "n/a"
    sys_tok = len(SYSTEM_PROMPT) / 4.2          # the 1-line system prompt both runs share
    d = statistics.median(r["input_total"] - first[r["id"]] for r in ctrl)
    return d + sys_tok, "approx: control input minus the first run's input for the same ticket"


def arm_costs(prov, s, prices) -> dict:
    out = {"batch": cost(prov, s, rates(prices, prov, "batch")),
           "std_uncached": uncached_cost(s, rates(prices, prov, "standard")),
           "batch_uncached": uncached_cost(s, rates(prices, prov, "batch"))}
    if prov == "gemini":
        out["batch_std_read"] = cost(prov, s, rates(prices, prov, "batch", gemini_read="standard"))
        out["batch_2027"] = cost(prov, s, rates(prices, prov, "batch", "2027"))
        out["batch_2027_std_read"] = cost(prov, s, rates(prices, prov, "batch", "2027", "standard"))
        out["std_uncached_2027"] = uncached_cost(s, rates(prices, prov, "standard", "2027"))
    return out


def side_costs(prov, arm, st, rd, prices) -> dict:
    """Pre-warm request (sync, standard price) and Gemini explicit cache create + storage."""
    out = {"promo": 0.0, "2027": 0.0, "note": ""}
    if ARMS[prov][arm]["prewarm"]:
        w = [r for r in read_jsonl(rd / "raw" / prov / f"{arm}_prewarm.jsonl") if r["status"] == "succeeded"]
        for r in w:
            out["promo"] += cost(prov, r, rates(prices, prov, "standard"))
            out["2027"] += cost(prov, r, rates(prices, prov, "standard", "2027"))
        out["note"] = "pre-warm request at standard price"
    if ARMS[prov][arm]["cache"] == "explicit" and st.get("gemini_cache"):
        gc = st["gemini_cache"]
        size = (gc.get("raw") or {}).get("usage_metadata", {}).get("total_token_count") or 0
        end = gc.get("deleted_at") or gc.get("expire_time")
        hours = (datetime.fromisoformat(end) - datetime.fromisoformat(gc["created_at"])
                 ).total_seconds() / 3600 if end else 24.0
        for scheme in ("promo", "2027"):
            r = rates(prices, prov, "standard", scheme)
            out[scheme] += size * r["input"] / 1e6 + size * hours * r["storage_per_hour"] / 1e6
        out["note"] = (f"explicit cache: {size:,} tokens created at the standard input rate "
                       f"(assumed) + {hours:.2f} h storage")
    return out


def collect(rd: Path) -> dict:
    prices = load_prices()
    st = json.loads((rd / "state.json").read_text()) if (rd / "state.json").exists() else {}
    data = {}
    for prov, defs in ARMS.items():
        arm_rows = {a: read_jsonl(rd / "raw" / prov / f"{a}_batch.jsonl") for a in defs}
        pre, pre_how = prefix_tokens(prov, arm_rows)
        arms_out = {}
        for arm, rows in arm_rows.items():
            if not rows:
                continue
            ok = [r for r in rows if r["status"] == "succeeded"]
            s = tsum(ok)
            c = arm_costs(prov, s, prices)
            side = side_costs(prov, arm, st, rd, prices)
            b = (st.get("batches") or {}).get(f"{prov}/{arm}", {})
            statuses = {}
            for r in rows:
                statuses[r["status"]] = statuses.get(r["status"], 0) + 1
            arms_out[arm] = {
                "n": len(rows), "ok": len(ok), "statuses": statuses, "tokens": s,
                "hit_requests": sum(r["cache_read"] > 0 for r in ok),
                "write_requests": sum(r["cache_write"] > 0 for r in ok),
                "prefix_share": s["cache_read"] / (len(ok) * pre) if pre and ok else None,
                "costs": c, "side": side,
                "accuracy": sum(r.get("label") == r.get("expected") for r in ok) / len(ok) if ok else None,
                "batch": b,
            }
        sync = read_jsonl(rd / "raw" / prov / "sync.jsonl")
        sok = [r for r in sync if r["status"] == "succeeded"]
        ss = tsum(sok)
        data[prov] = {"prefix": pre, "prefix_how": pre_how, "arms": arms_out,
                      "sync": {"n": len(sync), "ok": len(sok), "tokens": ss,
                               "hit_requests": sum(r["cache_read"] > 0 for r in sok),
                               "std_cached": cost(prov, ss, rates(prices, prov, "standard")),
                               "std_uncached": uncached_cost(ss, rates(prices, prov, "standard")),
                               "std_cached_2027": cost(prov, ss, rates(prices, prov, "standard", "2027")),
                               "latency": statistics.median(r["latency_s"] for r in sok) if sok else None,
                               "meta": (st.get("sync") or {}).get(prov, {})}}
    return {"state": st, "data": data, "prices": prices, "rd": rd}


def results_csv(c: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["provider", "arm", "n", "ok", *KEYS, "hit_requests", "prefix_share",
                "batch_cost", "batch_cost_2027", "batch_cost_std_read", "side_cost",
                "std_uncached_cost", "batch_id"])
    for prov, d in c["data"].items():
        for arm, a in d["arms"].items():
            cc = a["costs"]
            w.writerow([prov, arm, a["n"], a["ok"], *(a["tokens"][k] for k in KEYS),
                        a["hit_requests"],
                        f"{a['prefix_share']:.6f}" if a["prefix_share"] is not None else "",
                        f"{cc['batch']:.8f}", f"{cc.get('batch_2027', cc['batch']):.8f}",
                        f"{cc.get('batch_std_read', cc['batch']):.8f}",
                        f"{a['side']['promo']:.8f}", f"{cc['std_uncached']:.8f}",
                        a["batch"].get("batch_id", "")])
    return buf.getvalue()


def pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


# Things seen during the run of 2026-12-10 that the usage data alone does not show.
RUN_NOTES = """- **Gemini explicit caching could not be run.** `client.caches.create` for
  `gemini-3.8-flash` returned `404 Not Found` with an empty message every time: at 02:35 UTC
  during submission, in `checks/gemini_cache_probe.py` (both `gemini-3.8-flash` and
  `models/gemini-3.8-flash`), and on {retries}. `models.list` nonetheless reports
  `createCachedContent` for that model. The request was well formed (the SDK adds the `models/` prefix itself). So the
  docs' "Context caching is supported for batch requests" could not be tested on this
  model with this key; only implicit caching was measured for Gemini.
- **Pre-warming made no difference** for Anthropic or OpenAI. The Anthropic pre-warm request
  wrote the 1-hour cache (5,651 tokens) at 02:21:46 UTC; its batch was submitted at 02:23:53,
  and one request inside the batch still wrote the same prefix again, exactly as in the
  un-warmed arms. This suggests batch requests do not see a cache entry written by a
  synchronous request, but it is one run per arm.
- **5-minute and 1-hour caches gave the same result** because every batch finished in under
  4 minutes; a slower batch could separate them.
- **Gemini implicit hits were partial:** the median hit covered 3,421 of about 5,435 prefix
  tokens, the same partial match seen in the sync sample (2 of 20 hits).
- **OpenAI usage reports no cache writes** for `gpt-5.4-mini` (`cache_write_tokens` is null),
  and its pricing lists no write price, so writes cost nothing extra here as far as usage shows.
- **Gemini batch responses carry `serviceTier: SERVICE_TIER_STANDARD`** in their usage block.
  Only a label: Cloud Billing charged those requests at batch rates (see "Billed amounts").
- **Submission was sequential, not simultaneous:** each ~23 MB batch took 1-4 minutes to
  upload, so the nine batches went in over 18 minutes (02:16-02:35 UTC). Each arm has its own
  prefix, so this does not let one arm warm another's cache.
- **Accuracy** was 98.1-99.1% in every arm. In the first run, without the guide, it was
  94.8% (Anthropic), 98.1% (OpenAI) and 94.4% (Gemini), so the guide helped Anthropic and
  Gemini by about 3-4 points and OpenAI hardly at all."""


def retry_text(st: dict) -> str:
    """Later `go` retries of the explicit cache, from state.json."""
    times = [e["at"][11:16] for e in st.get("gemini_cache_errors") or []]
    if not times:
        return "no later retry"
    return (f"{len(times)} later retr{'y' if len(times) == 1 else 'ies'} of `go` at "
            + ", ".join(times) + " UTC")


def findings(c: dict) -> list[str]:
    """Data-driven verdict per provider, then the run notes."""
    p, data = c["prices"], c["data"]
    out = ["## Findings", ""]
    for prov, d in data.items():
        ctrl = d["arms"].get("control")
        cached = {a: v for a, v in d["arms"].items() if a != "control"}
        if not ctrl or not cached:
            continue
        br = rates(p, prov, "batch")
        ci = ctrl["tokens"]["input_total"] * br["input"] / 1e6
        parts = []
        for arm, a in cached.items():
            ai = a["costs"]["batch"] - a["tokens"]["output"] * br["output"] / 1e6 + a["side"]["promo"]
            total = a["costs"]["batch"] + a["side"]["promo"]
            parts.append(f"{arm}: {a['hit_requests']:,}/{a['ok']:,} requests hit, input cost "
                         f"{100 * (ai / ci - 1):+.0f}% vs control, {pct(1 - total / a['costs']['std_uncached'])} "
                         "below standard uncached")
        best = max(cached.values(), key=lambda a: a["hit_requests"])
        verdict = ("yes, the cache rate shows up on top of batch in usage"
                   if best["hit_requests"] >= 0.5 * best["ok"] else
                   "only marginally: few batch requests hit the cache")
        out.append(f"- **{PROV_NAME[prov]}: {verdict}.** " + "; ".join(parts) + ".")
    out += ["", "All of the above is computed from usage. Checked against each provider's "
            "billing dashboard (details under \"Billed amounts\"):", ""]
    import yaml
    bp = c["rd"] / "billing.yaml"
    bill = (yaml.safe_load(bp.read_text()) if bp.exists() else None) or {}
    for prov in c["data"]:
        v = (bill.get(prov) or {}).get("verdict")
        out.append(f"- **{PROV_NAME[prov]}:** {v or 'not yet checked against the dashboard.'}")
    out += ["",
            "Observations from the run:", "", RUN_NOTES.format(retries=retry_text(c["state"])), ""]
    return out


def build(rd: Path | None = None) -> str:
    rd = rd or HERE / "results"
    c = collect(rd)
    (rd / "results.csv").write_text(results_csv(c))
    st, data = c["state"], c["data"]
    L = ["# Does prompt caching stack with the batch discount?", "",
         f"Generated {datetime.now().astimezone().isoformat(timespec='seconds')} from the raw "
         "per-request JSONL in `results/raw/`. Same 1,000 tickets as the first run, each "
         "preceded by a ~5,000-token labeling guide (`data/guidelines.md`).", "",
         "**Every dollar figure in this file is computed from provider-reported usage times "
         "list prices.** The section \"Billed amounts\" compares it with what each provider "
         "billed.", ""]

    L += findings(c)

    # ---- headline
    L += ["## Headline: arm 1 (uncached) vs arm 2 (cached), both through batch", "",
          "| Provider | Arm | Requests with cache reads | Prefix tokens from cache "
          "| Cost, computed from usage | vs control | Effective discount vs standard uncached |",
          "|---|---|---|---|---|---|---|"]
    for prov, d in data.items():
        ctrl = d["arms"].get("control")
        for arm, a in d["arms"].items():
            total = a["costs"]["batch"] + a["side"]["promo"]
            vs = f"{100 * (total / (ctrl['costs']['batch'] + ctrl['side']['promo']) - 1):+.1f}%" \
                if ctrl and arm != "control" else "—"
            L.append(f"| {PROV_NAME[prov]} | {arm} | {a['hit_requests']:,} / {a['ok']:,} "
                     f"({pct(a['hit_requests'] / a['ok'] if a['ok'] else None)}) "
                     f"| {pct(a['prefix_share'])} | ${total:.4f} | {vs} "
                     f"| {pct(1 - total / a['costs']['std_uncached'] if a['costs']['std_uncached'] else None)} |")
    L += ["", "Gemini is at promotional rates with cache reads at the Batch-tab rate here; "
          "the other readings are in the Gemini table below. Pre-warm requests and the "
          "explicit cache's creation and storage are included in their arm's cost.", ""]

    # ---- tokens
    L += ["## Tokens per arm (sums over successful requests, from provider usage)", "",
          "| Provider | Arm | OK / total | Uncached input | Cache read | Cache write 5m "
          "| Cache write 1h | Cache write (OpenAI) | Total input | Output | Label accuracy |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for prov, d in data.items():
        for arm, a in d["arms"].items():
            t = a["tokens"]
            L.append(f"| {prov} | {arm} | {a['ok']:,} / {a['n']:,} | {t['input_uncached']:,} "
                     f"| {t['cache_read']:,} | {t['cache_write_5m']:,} | {t['cache_write_1h']:,} "
                     f"| {t['cache_write']:,} | {t['input_total']:,} | {t['output']:,} "
                     f"| {pct(a['accuracy'])} |")
    L += ["", "Prefix size used for \"prefix tokens from cache\":", ""]
    for prov, d in data.items():
        L.append(f"- {prov}: {d['prefix']:,.0f} tokens ({d['prefix_how']}); documented "
                 f"minimum {MIN_CACHEABLE[prov] or 'not published for this model'}"
                 if d["prefix"] else f"- {prov}: n/a")
    L += ["- OpenAI reports `cached_tokens` rounded down to a multiple of 128 and only up to "
          "the last internal breakpoint, so its share stays below 100% even when every "
          "request hits.", ""]

    # ---- costs per arm
    L += ["## Cost per arm, computed from usage", "",
          "| Provider | Arm | Batch, with cache rates | Side costs | Same tokens at batch, no cache "
          "| Same tokens at standard, no cache |", "|---|---|---|---|---|---|"]
    for prov, d in data.items():
        for arm, a in d["arms"].items():
            cc = a["costs"]
            side = f"${a['side']['promo']:.4f} ({a['side']['note']})" if a["side"]["note"] else "—"
            L.append(f"| {prov} | {arm} | ${cc['batch']:.4f} | {side} | ${cc['batch_uncached']:.4f} "
                     f"| ${cc['std_uncached']:.4f} |")
    g = data.get("gemini", {}).get("arms", {})
    if g:
        L += ["", "### Gemini, four ways", "",
              "The pricing page's Batch tab lists a context-caching rate of half the standard "
              "one, while the batch-api page says batch cache hits pay \"the standard context "
              "caching rates\". The bill settled it: the batch cache reads were charged at the "
              "Batch-tab rate (first column). The promotional rates end on 2026-12-31.", "",
              "| Arm | Promo, Batch-tab cache rate | Promo, standard cache rate "
              "| 2027, Batch-tab cache rate | 2027, standard cache rate |", "|---|---|---|---|---|"]
        for arm, a in g.items():
            cc, sd = a["costs"], a["side"]
            L.append(f"| {arm} | ${cc['batch'] + sd['promo']:.4f} | ${cc['batch_std_read'] + sd['promo']:.4f} "
                     f"| ${cc['batch_2027'] + sd['2027']:.4f} | ${cc['batch_2027_std_read'] + sd['2027']:.4f} |")

    # ---- stacking verdict
    L += ["", "## Does the cache discount show up on top of batch?", "",
          "Arm 2 vs arm 1 for each provider: same tickets, same token count, both batch. "
          "\"Cache saving\" is what the cached arm saved on input relative to the control, as "
          "a share of the control's input cost. If caching did nothing under batch this is "
          "about 0%; if every prefix token were read at the cache rate it would approach "
          "the cache discount on the prefix share of input.", ""]
    p = c["prices"]
    for prov, d in data.items():
        ctrl = d["arms"].get("control")
        for arm, a in d["arms"].items():
            if arm == "control" or not ctrl:
                continue
            br = rates(p, prov, "batch")
            ci = ctrl["tokens"]["input_total"] * br["input"] / 1e6
            ai = a["costs"]["batch"] - a["tokens"]["output"] * br["output"] / 1e6
            ai_side = ai + a["side"]["promo"]
            L.append(f"- **{prov} {arm}**: input cost ${ai_side:.4f} vs control ${ci:.4f} "
                     f"({pct(1 - ai_side / ci if ci else None)} cache saving); "
                     f"{a['hit_requests']:,} of {a['ok']:,} requests read from cache, "
                     f"{a['tokens']['cache_read']:,} cached tokens"
                     + (f", {a['tokens']['cache_write']:,} written" if prov == "anthropic" else "")
                     + ". Control cache reads: "
                     f"{ctrl['tokens']['cache_read']:,} (should be 0).")
    L += ["", "Usage-reported cached tokens show the provider *recognised* a cache hit under "
          "batch. Whether the bill applied the cache rate on top of the batch rate can only "
          "be confirmed against the billed amounts below.", ""]

    # ---- sync baseline
    L += ["## Sync sample: standard-price caching baseline (20 requests per provider)", "",
          "Sent one after another, same prefix (own reference code), cache on "
          "(Anthropic 5m, OpenAI `prompt_cache_key`, Gemini implicit).", "",
          "| Provider | OK | Requests with cache reads | Cached tokens | Cost with cache "
          "| Same tokens, no cache | Saving | Median latency |", "|---|---|---|---|---|---|---|---|"]
    for prov, d in data.items():
        s = d["sync"]
        if not s["n"]:
            continue
        L.append(f"| {prov} | {s['ok']} / {s['n']} | {s['hit_requests']} | {s['tokens']['cache_read']:,} "
                 f"| ${s['std_cached']:.4f} | ${s['std_uncached']:.4f} "
                 f"| {pct(1 - s['std_cached'] / s['std_uncached'] if s['std_uncached'] else None)} "
                 f"| {s['latency']:.2f}s |" if s["latency"] is not None else f"| {prov} | 0 / {s['n']} |")

    # ---- batch ids and times
    L += ["", "## Batch ids and times (for matching dashboard line items)", "",
          "All times UTC, as reported by the provider where it gives them.", "",
          "| Provider / arm | Batch id | Submitted | Ended | Turnaround | Final status | Pre-warm at |",
          "|---|---|---|---|---|---|---|"]
    for key, b in (st.get("batches") or {}).items():
        L.append(f"| {key} | `{b.get('batch_id')}` | {b.get('submitted_at')} | {b.get('completed_at', '—')} "
                 f"| {dur(b.get('submitted_at'), b.get('completed_at'))} | {b.get('final_status', b.get('status'))} "
                 f"| {(b.get('prewarm') or {}).get('at', '—')} |")
    for prov, d in data.items():
        m = d["sync"]["meta"]
        if m:
            L.append(f"| {prov} / sync sample | (20 sync requests) | {m.get('started_at')} "
                     f"| {m.get('ended_at')} | {dur(m.get('started_at'), m.get('ended_at'))} | — | — |")
    gc = st.get("gemini_cache")
    if gc:
        L += ["", f"Gemini explicit cache `{gc['name']}`: created {gc['created_at']}, "
              f"deleted {gc.get('deleted_at') or 'not deleted (expires ' + str(gc.get('expire_time')) + ')'}."]
    L += ["", f"Run nonce `{st.get('nonce')}` (salts the reference codes so arms and reruns "
          "never share a cache).", ""]

    # ---- billed
    L += billed_section(rd, c)
    L += [DOCS, ""]
    return "\n".join(L)


TOKEN_KEYS = ("input_uncached", "cache_read", "cache_write_5m", "cache_write_1h", "output")
TOKEN_LABEL = {"input_uncached": "Uncached input", "cache_read": "Cache read",
               "cache_write_5m": "Cache write 5m", "cache_write_1h": "Cache write 1h",
               "output": "Output"}


def recorded_tokens(rd: Path, prov: str) -> dict:
    """All of a provider's recorded traffic, by tier: batch files vs sync sample + pre-warm.
    Besides the token types: input_total (cached + uncached input) and requests."""
    keys = (*TOKEN_KEYS, "input_total")
    out = {t: {**dict.fromkeys(keys, 0), "requests": 0} for t in ("batch", "standard")}
    for f in sorted((rd / "raw" / prov).glob("*.jsonl")):
        tier = "batch" if f.name.endswith("_batch.jsonl") else "standard"
        for r in read_jsonl(f):
            if r["status"] == "succeeded":
                out[tier]["requests"] += 1
                for k in keys:
                    out[tier][k] += r.get(k) or 0
    return out


def billed_section(rd: Path, c: dict) -> list[str]:
    import yaml
    path = rd / "billing.yaml"
    bill = (yaml.safe_load(path.read_text()) if path.exists() else None) or {}
    L = ["## Billed amounts (from each provider's dashboard)", "",
         "Dashboard figures are typed into `results/billing.yaml` by hand; this section compares "
         "them with the usage recorded in `results/raw/`.", "",
         "| Provider | Dashboard source | Billed amount | Computed from usage "
         "(all arms + sync + pre-warm) | Difference |", "|---|---|---|---|---|"]
    for prov, d in c["data"].items():
        comp = sum(a["costs"]["batch"] + a["side"]["promo"] for a in d["arms"].values()) \
            + d["sync"]["std_cached"]
        b = bill.get(prov) or {}
        billed = b.get("billed_usd")
        L.append(f"| {PROV_NAME[prov]} | {b.get('source') or ''} "
                 f"| {'$' + format(billed, '.4f') if billed is not None else '_not yet_'} "
                 f"| ${comp:.4f} | {('-' if billed < comp else '+') + '$' + format(abs(billed - comp), '.4f') if billed is not None else ''} |")
    for prov in c["data"]:
        b = bill.get(prov) or {}
        if not b.get("tokens") and not b.get("tokens_by_tier"):
            if b.get("notes"):
                L += ["", f"### {PROV_NAME[prov]}", "", b["notes"]]
            continue
        rec = recorded_tokens(rd, prov)
        L += ["", f"### {PROV_NAME[prov]}: dashboard tokens vs recorded usage", "",
              f"Window: {b.get('window') or 'n/a'}.", "",
              "| Token type | Dashboard | Recorded | Match |", "|---|---|---|---|"]
        for k, v in (b.get("tokens") or {}).items():
            r = rec["batch"].get(k, 0) + rec["standard"].get(k, 0)
            L.append(f"| {TOKEN_LABEL.get(k, k)} | {v:,} | {r:,} | {'yes' if v == r else f'no ({v - r:+,})'} |")
        for tier, v in (b.get("tokens_by_tier") or {}).items():
            # either one total over all token types, or {requests, input_total, output, ...}
            items = v.items() if isinstance(v, dict) else [("all", v)]
            for k, dv in items:
                r = (sum(rec[tier][t] for t in TOKEN_KEYS) if k == "all" else rec[tier][k])
                label = {"all": "All types", "input_total": "Input (cached + uncached)",
                         "requests": "Requests"}.get(k, TOKEN_LABEL.get(k, k))
                L.append(f"| {label}, {tier} | {dv:,} | {r:,} | "
                         f"{'yes' if dv == r else f'no ({dv - r:+,})'} |")
        if b.get("notes"):
            L += ["", b["notes"]]
    L += ["", "Gemini's explicit-cache attempts all returned 404 (see Findings), so no cache was "
          "created and no cache storage should be billed.", ""]
    return L


DOCS = """## What the docs say (checked 2026-12-08)

Anthropic:
- Batch + cache: "Batch API and prompt caching discounts can be combined." ([pricing](https://platform.claude.com/docs/en/about-claude/pricing))
- Cache hits in batches: "cache hits are provided on a best-effort basis." Typical range quoted: "30 percent to 98 percent". ([batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing))
- Duration: "consider using the 1-hour cache duration" for batches with shared context. (batch processing)
- Minimum: "4,096 tokens for ... Claude Haiku 4.5". Shorter prompts are processed without caching, "and no error is returned." ([prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching))
- No batch price is listed for cache writes or reads; the batch rates used here are the standard cache rates halved.

OpenAI:
- The Batch pricing table lists `gpt-5.4-mini` cached input at $0.0375 per 1M (standard $0.075). ([pricing](https://developers.openai.com/api/docs/pricing))
- Neither the batch guide nor the caching guide says in words that the two discounts combine. The batch guide says only "50% cost discount compared to synchronous APIs". ([batch](https://developers.openai.com/api/docs/guides/batch))
- Minimum: for models before GPT-5.6 it "varies with request settings"; no number is given for `gpt-5.4-mini`. ([prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching))
- `prompt_cache_key`: "Keys influence routing; they do not pin requests to a machine". Guidance is about 15 requests per minute per key. (prompt caching)

Gemini:
- "Context caching is supported for batch requests." A batch cache hit pays "the standard context caching rates". ([batch API](https://aistudio.google.com/docs/batch-api))
- The pricing page's Batch tab nonetheless lists context caching at $0.0375 per 1M "through December 31, 2026" ($0.075 from 2027). ([pricing](https://aistudio.google.com/docs/pricing))
- Implicit caching "offers no guaranteed retention window or cost savings." Minimum for `gemini-3.8-flash`: 4,096 tokens. ([caching](https://aistudio.google.com/docs/caching))
- Whether implicit caching applies to batch requests: not stated."""


if __name__ == "__main__":
    rd = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE / "results"
    (rd / "summary.md").write_text(build(rd))
    print(f"wrote {rd / 'summary.md'} and results.csv")
