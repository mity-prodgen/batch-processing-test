"""Does prompt caching stack with the batch discount? 10 batches of the same 1,000 tickets.

    python experiments/caching/run.py estimate   # offline cost estimate, no API calls
    python experiments/caching/run.py go         # sync samples, prefix check, estimate, ask, submit all
    python experiments/caching/run.py poll       # wait, download, delete the Gemini cache, write report
    python experiments/caching/run.py report     # rebuild summary.md offline

`go` refuses to submit if the worst case is over --budget (default $30). Batch ids and
times are kept in results/state.json, so `poll` can be interrupted and rerun, and `go`
skips anything already submitted.
"""
import argparse
import json
import os
import secrets
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import arms  # noqa: E402  (also puts the repo root on sys.path)
from arms import ARMS, MIN_CACHEABLE, WARMUP_TICKET, make, split_usage  # noqa: E402
from costing import cost, load_prices, rates, uncached_cost  # noqa: E402
from dataset import load_or_create  # noqa: E402
from providers import now, record  # noqa: E402

RESULTS = HERE / "results"
RAW = RESULTS / "raw"
STATE = RESULTS / "state.json"
DATA = arms.ROOT / "data" / "tickets.jsonl"
GEMINI_CACHE_TTL_S = 24 * 3600     # covers the 24h batch window; deleted as soon as the batch ends
MARGIN = 1.05                      # prefix must clear the documented minimum by 5%

# Typical output per request in the first run (batch), and the hard caps sent.
EST_OUT = {"anthropic": 4, "openai": 4, "gemini": 41}
CAP_OUT = {"anthropic": 16, "openai": 32, "gemini": 1024}
# Offline token estimate for the ~23 KB prefix: chars per token, expected and pessimistic.
CPT = {"anthropic": 3.9, "openai": 4.2, "gemini": 4.4}
CPT_WORST = 3.5
TICKET_PART = 30                   # "Ticket: ..." user message incl. framing, first run


# --------------------------------------------------------------------------- io
def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, default=str) + "\n" for r in rows))


def load_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(st: dict) -> None:
    """Merge `st` into what is on disk, then write atomically, so two processes (e.g.
    `go` still submitting while `poll` runs) can never drop each other's batches.
    A batch entry marked done is never replaced by a not-done copy; a Gemini cache
    entry with a deletion time is never replaced by one without. Updates `st` in place."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    disk = load_state()
    merged = {**disk, **{k: v for k, v in st.items() if k != "batches"}}
    batches = dict(disk.get("batches") or {})
    for k, v in (st.get("batches") or {}).items():
        d = batches.get(k)
        if d is None or not (d.get("status") == "done" and v.get("status") != "done"):
            batches[k] = v
    merged["batches"] = batches
    dgc, sgc = disk.get("gemini_cache"), st.get("gemini_cache")
    if dgc and dgc.get("deleted_at") and not (sgc or {}).get("deleted_at"):
        merged["gemini_cache"] = dgc
    tmp = STATE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged, indent=2) + "\n")
    tmp.replace(STATE)
    st.clear()
    st.update(merged)


GO_PID = RESULTS / "go.pid"


def go_running() -> bool:
    """True while a `go` process is still submitting (it leaves go.pid for its lifetime)."""
    try:
        pid = int(GO_PID.read_text())
        os.kill(pid, 0)
        return True
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return False


def raw_path(provider: str, name: str) -> Path:
    return RAW / provider / f"{name}.jsonl"


def enrich(rows, provider, arm, tickets):
    truth = {t["id"]: t["label"] for t in tickets}
    for r in rows:
        r["arm"], r["expected"] = arm, truth.get(r["id"])
        if r["status"] == "succeeded" and r.get("raw"):
            r.update(split_usage(provider, r["raw"]))
    return rows


def models() -> dict:
    p = load_prices()
    return {prov: p[prov]["model"] for prov in ARMS}


# --------------------------------------------------------------------------- estimate
def token_guess(sample: dict | None) -> dict:
    """provider -> (total input per request, prefix tokens, pessimistic total)."""
    chars = len(arms.prefix("00000000"))
    out = {}
    for prov in ARMS:
        rows = [r for r in (sample or {}).get(prov, []) if r["status"] == "succeeded"]
        if rows:
            total = statistics.mean(r["input_total"] for r in rows)
            pre = max(r["cache_read"] + r["cache_write"] for r in rows) if prov == "anthropic" \
                else total - TICKET_PART
            out[prov] = (total, pre or total - TICKET_PART, total * 1.02, True)
        else:
            pre = chars / CPT[prov]
            out[prov] = (pre + TICKET_PART, pre, chars / CPT_WORST + TICKET_PART, False)
    return out


def estimate(sample=None, n=1000, sync_n=20) -> dict:
    """Batch cost per arm at three cache outcomes, plus sync sample and side costs.
    hit = share of requests that read the prefix from cache; Anthropic misses are writes."""
    p = load_prices()
    toks = token_guess(sample)
    est_out = dict(EST_OUT)
    for prov in ARMS:                      # measured mean output, when there is a sample
        ok = [r for r in (sample or {}).get(prov, []) if r["status"] == "succeeded"]
        if ok:
            est_out[prov] = statistics.mean(r["output"] for r in ok)
    rows, worst_total, mid_total = [], 0.0, 0.0
    for prov, arm_defs in ARMS.items():
        total, pre, total_worst, measured = toks[prov]
        br, sr = rates(p, prov, "batch"), rates(p, prov, "standard")

        def arm_cost(arm, hit, tot, out, r=br, k=n):
            cfg = ARMS[prov].get(arm, {"cache": arms.SYNC_CACHE[prov]})
            pre_ = pre * tot / total
            s = dict(input_uncached=k * (tot - pre_), cache_read=0, cache_write=0,
                     cache_write_5m=0, cache_write_1h=0, input_total=k * tot, output=k * out)
            if cfg["cache"] is None:
                s["input_uncached"] = k * tot
            elif prov == "anthropic":
                s["cache_read"] = hit * k * pre_
                s["cache_write_" + cfg["cache"]] = (1 - hit) * k * pre_
            else:
                s["cache_read"] = hit * k * pre_
                s["input_uncached"] += (1 - hit) * k * pre_
            return cost(prov, s, r)

        for arm in arm_defs:
            worst = arm_cost(arm, 0.0, total_worst, CAP_OUT[prov])
            row = {"provider": prov, "arm": arm, "measured_tokens": measured,
                   "tokens_per_req": round(total), "prefix_tokens": round(pre),
                   "hit0": arm_cost(arm, 0.0, total, est_out[prov]),
                   "hit50": arm_cost(arm, 0.5, total, est_out[prov]),
                   "hit95": arm_cost(arm, 0.95, total, est_out[prov]), "worst": worst}
            if arm_defs[arm]["prewarm"]:            # one sync request, written at standard price
                w = arm_cost(arm, 0.0, total_worst, CAP_OUT[prov], r=sr, k=1)
                row["worst"] += w
                for h in ("hit0", "hit50", "hit95"):
                    row[h] += arm_cost(arm, 0.0, total, est_out[prov], r=sr, k=1)
            if arm_defs[arm]["cache"] == "explicit":  # create once + store up to 24h
                create = pre * sr["input"] / 1e6
                store = pre * sr["storage_per_hour"] * GEMINI_CACHE_TTL_S / 3600 / 1e6
                row["worst"] += create + store
                for h in ("hit0", "hit50", "hit95"):
                    row[h] += create + store * 0.25 / 24     # expected: ~15 min of storage
            rows.append(row)
        # sync sample: first request writes, the rest read (worst: all write, cap output)
        sync_mid = arm_cost("sync", (sync_n - 1) / sync_n, total, est_out[prov], r=sr, k=sync_n)
        sync_worst = arm_cost("sync", 0.0, total_worst, CAP_OUT[prov], r=sr, k=sync_n)
        rows.append({"provider": prov, "arm": "sync sample (20, standard)",
                     "measured_tokens": measured, "tokens_per_req": round(total),
                     "prefix_tokens": round(pre),
                     "hit0": arm_cost("sync", 0.0, total, est_out[prov], r=sr, k=sync_n),
                     "hit50": sync_mid,
                     "hit95": sync_mid, "worst": sync_worst})
    for r in rows:
        worst_total += r["worst"]
        mid_total += r["hit50"]
    return {"rows": rows, "worst_total": worst_total, "mid_total": mid_total,
            "hit0_total": sum(r["hit0"] for r in rows),
            "hit95_total": sum(r["hit95"] for r in rows)}


def print_estimate(est: dict) -> None:
    print(f"{'provider':<10} {'arm':<27} {'tok/req':>7} {'prefix':>6}  "
          f"{'0% hits':>8} {'50% hits':>9} {'95% hits':>9} {'worst':>8}")
    for r in est["rows"]:
        tag = "" if r["measured_tokens"] else "~"
        print(f"{r['provider']:<10} {r['arm']:<27} {tag + str(r['tokens_per_req']):>7} "
              f"{tag + str(r['prefix_tokens']):>6}  ${r['hit0']:>7.3f} ${r['hit50']:>8.3f} "
              f"${r['hit95']:>8.3f} ${r['worst']:>7.3f}")
    print(f"\n{'total':<38} {'':>7}  ${est['hit0_total']:>7.2f} ${est['mid_total']:>8.2f} "
          f"${est['hit95_total']:>8.2f} ${est['worst_total']:>7.2f}")
    print("\n~ = estimated from characters (no API call yet); otherwise from the sync sample.\n"
          "Hit columns: share of cached-arm requests that read the prefix from cache. For\n"
          "Anthropic every miss is a cache write (1.25x or 2x input). Worst: no hits, every\n"
          "Anthropic cached request writes, every request uses its full output cap, input\n"
          "2% above the sync sample (3.5 chars/token before one exists), and the Gemini\n"
          "explicit cache stored for its full 24h TTL.\n"
          "Gemini at promo rates (through 2026-12-31), cache reads at the Batch-tab rate.")


# --------------------------------------------------------------------------- go
def run_sync_samples(st, tickets, sync_n) -> dict:
    nonce, mdl = st["nonce"], models()

    def one(prov):
        p = make(prov, mdl[prov], nonce, "sync")
        t0 = now()
        rows = []
        for t in tickets[:sync_n]:          # sequential, so request 2+ can read the cache
            rows.append(p.sync(t))
        rows = enrich(rows, prov, "sync", tickets)
        for i, r in enumerate(rows):
            r["order"] = i
        write_jsonl(raw_path(prov, "sync"), rows)
        return prov, rows, {"started_at": t0, "ended_at": now(), "n": len(rows)}

    out = {}
    with ThreadPoolExecutor(max_workers=len(ARMS)) as ex:
        for prov, rows, meta in ex.map(one, ARMS):
            out[prov] = rows
            st.setdefault("sync", {})[prov] = meta
    save_state(st)
    return out


def gate(sample: dict) -> list[str]:
    """Problems that should stop the submission."""
    problems = []
    for prov, rows in sample.items():
        ok = [r for r in rows if r["status"] == "succeeded"]
        hits = sum(r["cache_read"] > 0 for r in ok)
        if len(ok) < len(rows):
            first = next(r for r in rows if r["status"] != "succeeded")
            problems.append(f"{prov}: {len(rows) - len(ok)} sync request(s) failed: "
                            f"{str(first['error'])[:300]}")
        if not ok:
            continue
        need = MIN_CACHEABLE[prov]
        if prov == "anthropic":
            pre = max(r["cache_read"] + r["cache_write"] for r in ok)
            print(f"[anthropic] prefix {pre:,} tokens (cache read+write); minimum {need:,}; "
                  f"{hits}/{len(ok)} sync requests read from cache")
            if pre < need * MARGIN:
                problems.append(f"anthropic: cached prefix {pre} < {need} x {MARGIN}")
        else:
            low = min(r["input_total"] for r in ok) - TICKET_PART
            print(f"[{prov}] ~{low:,} prefix tokens (input minus ticket); minimum "
                  f"{need or 'not published'}; {hits}/{len(ok)} sync requests read from cache")
            if need and low < need * MARGIN:
                problems.append(f"{prov}: prefix ~{low} < {need} x {MARGIN}")
            if prov == "openai" and not hits:
                problems.append("openai: no cached tokens in the sync sample, so the prefix "
                                "may be below gpt-5.4-mini's (unpublished) minimum")
        if prov == "gemini" and not hits:
            print("[gemini] note: implicit caching gave no hits in the sync sample "
                  "(it is opportunistic); continuing")
    return problems


def submit_all(st, tickets) -> None:
    nonce, mdl = st["nonce"], models()
    batches = st.setdefault("batches", {})
    for prov, arm_defs in ARMS.items():
        for arm, cfg in arm_defs.items():
            key = f"{prov}/{arm}"
            if key in batches:
                print(f"[{key}] already submitted ({batches[key]['batch_id']})")
                continue
            kw = {}
            if cfg["cache"] == "explicit":
                gc = st.get("gemini_cache")
                if not gc:
                    p0 = make(prov, mdl[prov], nonce, arm)
                    try:
                        gc = p0.create_cache(GEMINI_CACHE_TTL_S)
                    except Exception as e:
                        print(f"[{key}] cache creation failed, batch NOT submitted: {e!r}")
                        st.setdefault("gemini_cache_errors", []).append({"at": now(), "error": repr(e)})
                        save_state(st)
                        continue
                    st["gemini_cache"] = gc
                    save_state(st)
                    print(f"[{key}] created cache {gc['name']} (expires {gc['expire_time']})")
                kw["cache_name"] = gc["name"]
            p = make(prov, mdl[prov], nonce, arm, **kw)
            entry = {"model": mdl[prov], "arm": arm, "n": len(tickets)}
            if cfg["prewarm"]:
                w = p.sync(WARMUP_TICKET)
                w = enrich([w], prov, arm, tickets)[0]
                write_jsonl(raw_path(prov, f"{arm}_prewarm"), [w])
                entry["prewarm"] = {"at": now(), "status": w["status"],
                                    **{k: w.get(k) for k in ("cache_read", "cache_write",
                                                             "input_total", "output")},
                                    "request_id": (w.get("raw") or {}).get("id")}
                print(f"[{key}] pre-warm request: {w['status']}, "
                      f"cache write {w.get('cache_write')}, read {w.get('cache_read')}")
                if w["status"] != "succeeded":
                    print(f"[{key}] pre-warm failed ({w['error']}); submitting anyway")
            entry["local_submit_started"] = now()
            try:
                sub = p.submit(tickets)
            except Exception as e:
                print(f"[{key}] submission failed: {e!r}")
                continue
            entry.update(sub, status="submitted", local_submitted_at=now())
            batches[key] = entry
            save_state(st)
            print(f"[{key}] submitted {sub['batch_id']} at {sub['submitted_at']}")


def cmd_go(args) -> int:
    if go_running():
        print(f"another `go` is already running (pid {GO_PID.read_text().strip()}); not starting.")
        return 1
    GO_PID.parent.mkdir(parents=True, exist_ok=True)
    GO_PID.write_text(str(os.getpid()))
    try:
        return _go(args)
    finally:
        GO_PID.unlink(missing_ok=True)


def _go(args) -> int:
    tickets = load_or_create(DATA, 1000)
    st = load_state()
    if not st.get("nonce"):
        st["nonce"] = secrets.token_hex(4)
        st["models"] = models()
        save_state(st)
    missing = [p for p, c in arms.CLASSES.items() if not c.api_key()]
    if missing:
        print("missing API keys for: " + ", ".join(missing) + " (all three run together)")
        return 1
    if st.get("batches") and len(st["batches"]) == sum(len(a) for a in ARMS.values()):
        print("all batches already submitted; run `poll`.")
        return 0

    sample = {p: read_jsonl(raw_path(p, "sync")) for p in ARMS}
    if not all(sample.values()):
        print(f"running {args.sync_n} sync requests per provider with the cached prefix "
              "(providers in parallel, requests within a provider in order)...", flush=True)
        sample = run_sync_samples(st, tickets, args.sync_n)
    else:
        print("using the sync samples already in results/raw/ (delete them to resample)")

    problems = gate(sample)
    est = estimate(sample, len(tickets), args.sync_n)
    print()
    print_estimate(est)
    (RESULTS / "estimate.json").write_text(json.dumps({"generated_at": now(), **est}, indent=2))
    if problems:
        print("\nNOT submitting:\n  " + "\n  ".join(problems))
        return 1
    if est["worst_total"] > args.budget:
        print(f"\nNOT submitting: worst case ${est['worst_total']:.2f} > budget ${args.budget:.2f}")
        return 1
    n_b = sum(len(a) for a in ARMS.values())
    if args.yes:
        print(f"\n--yes: submitting whatever is not yet submitted of {n_b} batches of {len(tickets)} requests "
              f"(worst case ${est['worst_total']:.2f}, budget ${args.budget:.2f})", flush=True)
        ans = "y"
    else:
        ans = input(f"\nSubmit {n_b} batches of {len(tickets)} requests "
                    f"(worst case ${est['worst_total']:.2f})? [y/N] ")
    if ans.strip().lower() not in ("y", "yes"):
        print("not submitted.")
        return 1
    before = set(st.get("batches") or {})
    submit_all(st, tickets)
    new = sorted(set(st.get("batches") or {}) - before)
    missing = [f"{p}/{a}" for p, d in ARMS.items() for a in d if f"{p}/{a}" not in st["batches"]]
    print(f"\nsubmitted {len(new)} new batch(es) this time"
          + (f": {', '.join(new)}" if new else "") + ".")
    if missing:
        print("not submitted: " + ", ".join(missing))
    if new:
        print("next: python experiments/caching/run.py poll")
    return 0


# --------------------------------------------------------------------------- poll
def cmd_poll(args) -> int:
    """Re-reads state.json every round, so batches that `go` submits after `poll` starts
    are picked up, and keeps going until every batch has ended and `go` is done."""
    tickets = load_or_create(DATA, 1000)
    if not (load_state().get("batches") or go_running()):
        print("no batches have been submitted yet: run `go` first (nothing to poll).")
        return 1
    clients = {}
    try:
        while True:
            st = load_state()
            active = [k for k, v in (st.get("batches") or {}).items() if v["status"] != "done"]
            if not active and not go_running():
                break
            if not active:
                print(f"[{time.strftime('%H:%M:%S')}] waiting for `go` to submit more batches")
            for key in active:
                e = st["batches"][key]
                prov, arm = key.split("/")
                kw = {"cache_name": (st.get("gemini_cache") or {}).get("name")} \
                    if prov == "gemini" else {}
                p = clients.setdefault(key, make(prov, e["model"], st["nonce"], arm, **kw))
                try:
                    s = p.poll(e["batch_id"])
                except Exception as ex:
                    print(f"[{time.strftime('%H:%M:%S')}] {key}: poll failed ({ex!r}), will retry")
                    continue
                print(f"[{time.strftime('%H:%M:%S')}] {key}: {s['status']} {s['counts']}")
                if not s["done"]:
                    continue
                rows = p.fetch(e["batch_id"], tickets)
                seen = {r["id"] for r in rows}
                rows += [record(prov, e["model"], "batch", t["id"], "missing",
                                error=f"no result; batch ended as {s['status']}")
                         for t in tickets if t["id"] not in seen]
                rows.sort(key=lambda r: r["id"])
                write_jsonl(raw_path(prov, f"{arm}_batch"), enrich(rows, prov, arm, tickets))
                e.update(status="done", final_status=s["status"], counts=s["counts"],
                         completed_at=s["completed_at"] or now(), observed_done_at=now())
                save_state(st)
                ok = sum(r["status"] == "succeeded" for r in rows)
                print(f"    {key}: saved {len(rows)} results ({ok} succeeded)")
                gc = st.get("gemini_cache")
                if key == "gemini/explicit" and gc and not gc.get("deleted_at"):
                    try:
                        p.delete_cache(gc["name"])
                        gc["deleted_at"] = now()
                        print(f"    deleted cache {gc['name']}")
                    except Exception as ex:
                        gc["delete_error"] = repr(ex)
                        print(f"    could not delete cache {gc['name']}: {ex!r} "
                              "(it expires on its own at its TTL)")
                    save_state(st)
            time.sleep(args.poll_interval)
    except KeyboardInterrupt:
        print("\ninterrupted; batches keep running. Rerun `poll` to resume.")
        return 130
    n = len(load_state().get("batches") or {})
    total = sum(len(a) for a in ARMS.values())
    if n < total:
        print(f"note: only {n} of {total} batches were submitted")
    return cmd_report(args)


def cmd_report(args) -> int:
    import summarize
    out = summarize.build(RESULTS)
    (RESULTS / "summary.md").write_text(out)
    print(f"wrote {RESULTS / 'summary.md'}")
    return 0


def cmd_estimate(args) -> int:
    sample = {p: read_jsonl(raw_path(p, "sync")) for p in ARMS}
    print_estimate(estimate(sample if all(sample.values()) else None, 1000, args.sync_n))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["estimate", "go", "poll", "report"])
    ap.add_argument("--sync-n", type=int, default=20)
    ap.add_argument("--budget", type=float, default=30.0, help="refuse if worst case is above (USD)")
    ap.add_argument("--poll-interval", type=int, default=30)
    ap.add_argument("--yes", action="store_true",
                    help="skip the confirmation question (the budget check still applies)")
    args = ap.parse_args()
    return {"estimate": cmd_estimate, "go": cmd_go, "poll": cmd_poll,
            "report": cmd_report}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
