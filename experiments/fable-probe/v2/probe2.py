"""Fable 5.2 vs Opus 5.5 token-use probe, v2. See PLAN.md (written before the run).

    python experiments/fable-probe/v2/probe2.py items      # write data/items.json (45 prompts)
    python experiments/fable-probe/v2/probe2.py sample     # 4 sync requests per config + estimate
    python experiments/fable-probe/v2/probe2.py estimate   # reprint the estimate
    python experiments/fable-probe/v2/probe2.py submit     # asks; refuses over --budget
    python experiments/fable-probe/v2/probe2.py poll       # wait, download, grade, report
    python experiments/fable-probe/v2/probe2.py report     # rebuild results offline

8 configs: claude-fable-5-2 and claude-opus-5-5 at output_config.effort low / medium / high /
xhigh, no `thinking` parameter, max_tokens 64,000. 45 prompts (30 reasoning, 15 coding) x 3
repeats per config, one Message Batches batch per config. Coding replies are graded by running
hidden tests locally (coding2.grade_code).
"""
import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
THINKING = ROOT / "experiments" / "thinking"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(THINKING))
sys.path.insert(0, str(HERE))

import yaml  # noqa: E402

import coding2  # noqa: E402
import reasoning2  # noqa: E402
from configs import AnthropicThinking  # noqa: E402  (experiments/thinking/configs.py)
from providers import now, record  # noqa: E402
from report import cost  # noqa: E402
from tasks import parse_number, truncated  # noqa: E402

DATA = HERE / "data"
ITEMS = DATA / "items.json"
RESULTS = HERE / "results"
RAW = RESULTS / "raw"
STATE = RESULTS / "state.json"
ESTIMATE = RESULTS / "estimate.json"

MAX_TOKENS = 64_000
REPEATS = 3
EFFORTS = ("low", "medium", "high", "xhigh")
MODELS = {"fable": "claude-fable-5-2", "opus": "claude-opus-5-5"}
DEFAULTS = {"fable": "high", "opus": "medium"}
CONFIGS = {f"{fam}-{e}": dict(model=m, family=fam, effort=e)
           for fam, m in MODELS.items() for e in EFFORTS}
# Sync check: 2 reasoning + 2 coding per config (one spec task, one fix task).
SYNC_IDS = ("r-dice-2", "r-tower-1", "k-calc", "k-flatten")


class V2Provider(AnthropicThinking):
    """Only output_config.effort is set; no `thinking` field, no system prompt when the item has
    none. Sync calls stream (the SDK refuses long non-streaming calls)."""

    def __init__(self, model: str, effort: str):
        super().__init__(model, budget=None, max_tokens=MAX_TOKENS)
        self.effort = effort

    def _params(self, item) -> dict:
        p = {"model": self.model, "max_tokens": self.max_output_tokens,
             "messages": [{"role": "user", "content": item["user"]}],
             "output_config": {"effort": self.effort}}
        if item.get("system"):
            p["system"] = item["system"]
        return p

    def sync(self, item):
        def call():
            with self.client.messages.stream(**self._params(item)) as s:
                return self._fields(s.get_final_message())
        return self._timed_sync(item, call)

    def submit_requests(self, requests: list[dict]) -> dict:
        """requests: [{"custom_id", "item"}] -> one batch."""
        from providers import iso
        batch = self.client.messages.batches.create(requests=[
            {"custom_id": r["custom_id"], "params": self._params(r["item"])} for r in requests])
        return {"batch_id": batch.id, "submitted_at": iso(batch.created_at)}


def make(config: str) -> V2Provider:
    c = CONFIGS[config]
    return V2Provider(c["model"], c["effort"])


# --------------------------------------------------------------------------- io helpers
def prices() -> dict:
    return yaml.safe_load((ROOT / "prices.yaml").read_text())


def price_for(config: str) -> dict:
    return prices()[f"anthropic-{CONFIGS[config]['family']}"]


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, default=str) + "\n" for r in rows))


def load_json(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n")


def raw_path(config: str, mode: str) -> Path:
    return RAW / f"{config}_{mode}.jsonl"


# --------------------------------------------------------------------------- items
def all_items() -> list[dict]:
    return reasoning2.items() + coding2.items()


def probe_items() -> list[dict]:
    """The 45 recorded prompts, in recorded order, with their keys/tests attached."""
    if not ITEMS.exists():
        raise SystemExit("No data/items.json yet: run `probe2.py items` first.")
    recorded = json.loads(ITEMS.read_text())["items"]
    by_id = {it["id"]: it for it in all_items()}
    out = []
    for r in recorded:
        it = by_id[r["id"]]
        if it["user"] != r["user"]:
            raise SystemExit(f"{r['id']}: prompt text differs from data/items.json")
        out.append(it)
    return out


def cmd_items(args) -> int:
    if ITEMS.exists() and not args.fresh:
        print(f"{ITEMS.relative_to(ROOT)} already exists (use --fresh to rewrite).")
    else:
        save_json(ITEMS, {"reasoning_seed": reasoning2.SEED, "repeats": REPEATS,
                          "items": [{"id": it["id"], "kind": it["kind"], "family": it["family"],
                                     "key": it["key"], "user": it["user"]} for it in all_items()]})
        print(f"wrote {ITEMS.relative_to(ROOT)}")
    items = probe_items()
    print(f"{len(items)} prompts: {sum(i['kind'] == 'reasoning' for i in items)} reasoning, "
          f"{sum(i['kind'] == 'coding' for i in items)} coding")
    return 0


def requests_for(items: list[dict], repeats: int) -> list[dict]:
    return [{"custom_id": f"{it['id']}__{rep}", "item": it}
            for rep in range(1, repeats + 1) for it in items]


# --------------------------------------------------------------------------- enrich + grade
def message_of(raw: dict | None) -> dict:
    raw = raw or {}
    return raw.get("result", {}).get("message", {}) if "result" in raw else raw


def grade(item: dict, text: str | None) -> dict:
    if item["kind"] == "coding":
        return coding2.grade_code(item["id"], text)
    # Exact match: v2 keys are integers, some above 100,000, so the v1 tolerance (`same`,
    # relative 1e-4) would accept an answer that is off by one.
    value = parse_number(text)
    return {"parsed": value, "correct": value is not None and value == item["key"], "detail": ""}


def enrich(rows: list[dict], config: str, items: list[dict]) -> list[dict]:
    by_id = {it["id"]: it for it in items}
    c = CONFIGS[config]

    def one(r):
        item_id, _, rep = r["id"].partition("__")
        it = by_id.get(item_id, {})
        ok = r["status"] == "succeeded"
        msg = message_of(r.get("raw"))
        details = (msg.get("usage") or {}).get("output_tokens_details")
        stop = msg.get("stop_reason") if ok else None
        g = grade(it, r["output_text"]) if ok and it else \
            {"parsed": None, "correct": False, "detail": r.get("error") and str(r["error"])[:200]}
        r.pop("label", None)
        r.update(config=config, model=c["model"], effort=c["effort"], family_model=c["family"],
                 item_id=item_id, rep=int(rep) if rep.isdigit() else 0, kind=it.get("kind"),
                 item_family=it.get("family"), expected=it.get("key"), **g,
                 stop_reason=stop, refused=stop == "refusal",
                 truncated=bool(ok and truncated("anthropic", r.get("raw"))),
                 thinking_field=bool(details) and "thinking_tokens" in details,
                 thinking_tokens=r["reasoning_tokens"],
                 answer_tokens=r["output_tokens"] - r["reasoning_tokens"])
        return r

    with ThreadPoolExecutor(max_workers=8) as ex:   # coding grades run subprocesses
        return list(ex.map(one, rows))


# --------------------------------------------------------------------------- sample
def cmd_sample(args) -> int:
    if not V2Provider.api_key():
        print("set ANTHROPIC_API_KEY first")
        return 1
    items = probe_items()
    picks = [it for it in items if it["id"] in SYNC_IDS]
    print(f"sync check: {len(picks)} requests per config ({', '.join(SYNC_IDS)}), "
          f"{len(args.configs)} configs in parallel...", flush=True)

    def run(config):
        provider = make(config)
        rows = []
        for it in picks:
            r = provider.sync(it)
            r["id"] = f"{it['id']}__0"
            rows.append(r)
        rows = enrich(rows, config, items)
        write_jsonl(raw_path(config, "sync"), rows)
        bad = [r for r in rows if r["status"] != "succeeded"]
        msg = f"[{config}] {len(rows) - len(bad)}/{len(rows)} ok"
        if bad:
            msg += f"; first error: {str(bad[0]['error'])[:300]}"
        flags = [f"{r['item_id']}: {k}" for r in rows for k in ("refused", "truncated") if r.get(k)]
        flags += [f"{r['item_id']}: no thinking_tokens in usage" for r in rows
                  if r["status"] == "succeeded" and not r["thinking_field"]]
        return msg + ("; " + "; ".join(flags) if flags else "")

    with ThreadPoolExecutor(max_workers=len(args.configs)) as ex:
        for msg in ex.map(run, args.configs):
            print(msg, flush=True)
    print()
    return cmd_estimate(args)


# --------------------------------------------------------------------------- estimate
def build_estimate(configs, repeats: int) -> dict:
    items = probe_items()
    n = {k: sum(i["kind"] == k for i in items) for k in ("reasoning", "coding")}
    rows = []
    for config in configs:
        p = price_for(config)
        ok = [r for r in read_jsonl(raw_path(config, "sync")) if r["status"] == "succeeded"]
        by_kind = {k: [r for r in ok if r["kind"] == k] for k in n}
        if not all(by_kind.values()):
            rows.append({"config": config, "batch_est": None, "ok": len(ok)})
            continue
        mean_in = statistics.mean(r["input_tokens"] for r in ok)
        out_mean = {k: statistics.mean(r["output_tokens"] for r in v) for k, v in by_kind.items()}
        out_max = {k: max(r["output_tokens"] for r in v) for k, v in by_kind.items()}
        reqs = sum(n.values()) * repeats
        est_out = sum(out_mean[k] * n[k] for k in n) * repeats
        high_out = sum(out_max[k] * n[k] for k in n) * repeats
        rows.append({
            "config": config, "ok": len(ok), "sampled": len(SYNC_IDS),
            "correct": sum(bool(r["correct"]) for r in ok),
            "reasoning_out": out_mean["reasoning"], "coding_out": out_mean["coding"],
            "thinking_mean": statistics.mean(r["thinking_tokens"] for r in ok),
            "latency_max": max(r["latency_s"] for r in ok),
            "truncated": sum(r["truncated"] for r in ok), "refused": sum(r["refused"] for r in ok),
            "sync_cost": sum(cost(r["input_tokens"], r["output_tokens"], p["standard"]) for r in ok),
            "batch_est": cost(mean_in * reqs, est_out, p["batch"]),
            "batch_high": cost(mean_in * reqs, high_out, p["batch"]),
            "batch_cap": cost(mean_in * reqs, MAX_TOKENS * reqs, p["batch"]),
        })
    done = [r for r in rows if r["batch_est"] is not None]
    return {"generated_at": now(), "repeats": repeats, "n_items": len(items), "rows": rows,
            "complete": len(done) == len(rows),
            "requests": len(items) * repeats * len(rows),
            "batch_total": sum(r["batch_est"] for r in done),
            "batch_high_total": sum(r["batch_high"] for r in done),
            "batch_cap_total": sum(r["batch_cap"] for r in done),
            "sync_spent": sum(r["sync_cost"] for r in done)}


def print_estimate(est: dict) -> None:
    print(f"{'config':<13} {'ok':>4} {'right':>5} {'reason out':>11} {'code out':>9} "
          f"{'think':>7} {'lat max':>8} {'batch est':>10} {'@max':>9}")
    for r in est["rows"]:
        if r["batch_est"] is None:
            print(f"{r['config']:<13} {'no complete sync sample':>30}")
            continue
        print(f"{r['config']:<13} {r['ok']:>2}/{r['sampled']:<1} {r['correct']:>5} "
              f"{r['reasoning_out']:>11,.0f} {r['coding_out']:>9,.0f} {r['thinking_mean']:>7,.0f} "
              f"{r['latency_max']:>7.1f}s ${r['batch_est']:>9.2f} ${r['batch_high']:>8.2f}")
    if not any(r["batch_est"] is not None for r in est["rows"]):
        print("\nNo complete sync sample for any config, so no estimate.")
        return
    print(f"\nEstimated batch cost, {est['n_items']} prompts x {est['repeats']} repeats x "
          f"{len(est['rows'])} configs = {est['requests']:,} requests: ${est['batch_total']:.2f}")
    print(f"If every request used the largest sample output of its kind: ${est['batch_high_total']:.2f}")
    print(f"Hard ceiling if every request hit max_tokens={MAX_TOKENS:,}: ${est['batch_cap_total']:,.2f}")
    print(f"Already spent on the sync check (list prices): ${est['sync_spent']:.2f}")
    if not est["complete"]:
        print("Estimate is INCOMPLETE: some configs have no complete sync sample.")


def cmd_estimate(args) -> int:
    est = build_estimate(args.configs, args.repeats)
    save_json(ESTIMATE, est)
    print_estimate(est)
    return 0


# --------------------------------------------------------------------------- submit / poll
def cmd_submit(args) -> int:
    state = load_json(STATE)
    todo = [c for c in args.configs if c not in state or args.fresh]
    if not todo:
        print("everything selected is already submitted; use `poll` (or --fresh).")
        return 0
    est = build_estimate(todo, args.repeats)
    print_estimate(est)
    if not est["complete"]:
        print("Run `sample` for the missing configs first.")
        return 1
    if est["batch_total"] > args.budget:
        print(f"\nEstimate ${est['batch_total']:.2f} is over the ${args.budget:.2f} budget. "
              "Not submitting. Raise --budget only if you mean to.")
        return 1
    if not args.yes:
        answer = input(f"\nSubmit {len(todo)} batches (estimated ${est['batch_total']:.2f})? [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Not submitted.")
            return 1
    items = probe_items()
    reqs = requests_for(items, args.repeats)
    for config in todo:
        try:
            sub = make(config).submit_requests(reqs)
        except Exception as e:
            print(f"[{config}] submission failed: {e!r}")
            continue
        state[config] = {"config": config, **CONFIGS[config], "status": "submitted",
                         "n": len(reqs), "repeats": args.repeats, **sub}
        save_json(STATE, state)
        print(f"[{config}] submitted {sub['batch_id']} ({len(reqs)} requests) at "
              f"{sub['submitted_at']}", flush=True)
    return 0


def cmd_poll(args) -> int:
    state = load_json(STATE)
    active = {c: st for c, st in state.items() if st["status"] != "done" and c in args.configs}
    providers = {c: make(c) for c in active}
    items = probe_items()
    try:
        while active:
            for config in list(active):
                st = active[config]
                try:
                    status = providers[config].poll(st["batch_id"])
                except Exception as e:
                    print(f"[{time.strftime('%H:%M:%S')}] {config}: poll failed ({e!r}), will retry")
                    continue
                print(f"[{time.strftime('%H:%M:%S')}] {config}: {status['status']} "
                      f"{status['counts']}", flush=True)
                if not status["done"]:
                    continue
                rows = providers[config].fetch(st["batch_id"], items)
                seen = {r["id"] for r in rows}
                rows += [record("anthropic", st["model"], "batch", q["custom_id"], "missing",
                                error=f"no result; batch ended as {status['status']}")
                         for q in requests_for(items, st.get("repeats", REPEATS))
                         if q["custom_id"] not in seen]
                rows.sort(key=lambda r: r["id"])
                write_jsonl(raw_path(config, "batch"), enrich(rows, config, items))
                st.update(status="done", final_status=status["status"], counts=status["counts"],
                          observed_done_at=now(), completed_at=status["completed_at"] or now(),
                          completed_at_source="provider" if status["completed_at"] else "local clock")
                save_json(STATE, state)
                del active[config]
                print(f"    {config}: saved {len(rows)} results "
                      f"({sum(r['status'] == 'succeeded' for r in rows)} succeeded)", flush=True)
            if active:
                time.sleep(args.poll_interval)
    except KeyboardInterrupt:
        print("\nInterrupted; batches keep running. Rerun `poll` to resume.")
        return 130
    return cmd_report(args)


def cmd_report(args) -> int:
    import report2
    report2.write_all()
    print((RESULTS / "summary.md").read_text())
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["items", "sample", "estimate", "submit", "poll", "report"])
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--repeats", type=int, default=REPEATS)
    ap.add_argument("--budget", type=float, default=10.0,
                    help="refuse to submit if the estimated batch cost exceeds this (USD)")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    ap.add_argument("--fresh", action="store_true", help="rewrite items / resubmit configs")
    ap.add_argument("--poll-interval", type=int, default=60)
    args = ap.parse_args()
    args.configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    bad = [c for c in args.configs if c not in CONFIGS]
    if bad:
        raise SystemExit(f"unknown config: {', '.join(bad)} (choose from {', '.join(CONFIGS)})")
    return {"items": cmd_items, "sample": cmd_sample, "estimate": cmd_estimate,
            "submit": cmd_submit, "poll": cmd_poll, "report": cmd_report}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
