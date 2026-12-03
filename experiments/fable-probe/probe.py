"""Fable 5.2 vs Opus 5.5 token-use probe: 6 configs x the same 20 prompts via Message Batches.

    python experiments/fable-probe/probe.py items      # pick the 20 items once, write data/items.json
    python experiments/fable-probe/probe.py sample     # 2 sync requests per config (setup check) + estimate
    python experiments/fable-probe/probe.py estimate   # reprint the estimate from the sync files
    python experiments/fable-probe/probe.py submit     # asks first; refuses if the estimate is over --budget
    python experiments/fable-probe/probe.py poll       # wait, download, then write results/summary.md
    python experiments/fable-probe/probe.py report     # rebuild summary.md / results.csv offline

Configs: claude-fable-5-2 and claude-opus-5-5, each at output_config.effort low / medium / high.
Neither model can turn thinking off (thinking: disabled or budget_tokens returns 400), so no
`thinking` parameter is sent and effort is the only knob. Fable defaults to high, Opus 5.5 to
medium. max_tokens is 32,000 for every request; requests that hit it are flagged as truncated.
No refusal `fallbacks`: the Batches API rejects them, and a fallback would hide whose tokens
were spent. Refusals are counted and reported instead.

Reuses experiments/thinking (task loading, grading, the Anthropic provider and its batch
submit/poll/fetch) and the prices in prices.yaml.
"""
import argparse
import json
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
THINKING = ROOT / "experiments" / "thinking"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(THINKING))
sys.path.insert(0, str(HERE))   # first, so probe_report is this folder's

import yaml  # noqa: E402

from configs import AnthropicThinking  # noqa: E402  (experiments/thinking/configs.py)
from providers import now, record  # noqa: E402
from report import cost  # noqa: E402
from tasks import grade, load, truncated, visible_working  # noqa: E402

DATA = HERE / "data"
ITEMS = DATA / "items.json"
RESULTS = HERE / "results"
RAW = RESULTS / "raw"
STATE = RESULTS / "state.json"
ESTIMATE = RESULTS / "estimate.json"

MAX_TOKENS = 32_000
PER_TASK = 5
ITEM_SEED = 2026
# Plain-language names for the four task sets in experiments/thinking.
TASK_SETS = {"easy": "tickets", "hard": "one-step traps", "harder": "multi-step traps",
             "compute": "compute"}
# The 2 sync requests per config: the first multi-step trap and the first compute item of the
# 20. Compute is the heavy set, so the estimate prices the 5 compute items at the compute
# sample and the other 15 at the multi-step-trap sample (an over-estimate for tickets).
SYNC_TASKS = ("harder", "compute")

CONFIGS = {
    "fable-low":    dict(model="claude-fable-5-2", family="fable", effort="low"),
    "fable-medium": dict(model="claude-fable-5-2", family="fable", effort="medium"),
    "fable-high":   dict(model="claude-fable-5-2", family="fable", effort="high"),
    "opus-low":     dict(model="claude-opus-5-5", family="opus", effort="low"),
    "opus-medium":  dict(model="claude-opus-5-5", family="opus", effort="medium"),
    "opus-high":    dict(model="claude-opus-5-5", family="opus", effort="high"),
}
DEFAULTS = {"fable": "high", "opus": "medium"}   # each model's API default effort


class EffortProvider(AnthropicThinking):
    """Same Message Batches plumbing as the thinking experiment; the request sets only
    output_config.effort (no `thinking` field) and sync calls stream, because the SDK refuses
    non-streaming requests whose max_tokens implies a call over 10 minutes."""

    def __init__(self, model: str, effort: str):
        super().__init__(model, budget=None, max_tokens=MAX_TOKENS)
        self.effort = effort

    def _params(self, item) -> dict:
        return {
            "model": self.model,
            "max_tokens": self.max_output_tokens,
            "system": item["system"],
            "messages": [{"role": "user", "content": item["user"]}],
            "output_config": {"effort": self.effort},
        }

    def sync(self, item):
        def call():
            with self.client.messages.stream(**self._params(item)) as s:
                return self._fields(s.get_final_message())
        return self._timed_sync(item, call)


def make(config: str) -> EffortProvider:
    c = CONFIGS[config]
    return EffortProvider(c["model"], c["effort"])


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
def pick_items() -> list[dict]:
    """5 items per task set, each from a different family (tickets: a different label),
    chosen with a fixed seed. Returns [{"id", "task", "family"}]."""
    rng = random.Random(ITEM_SEED)
    out = []
    for task in TASK_SETS:
        pool = load(task)
        group = (lambda it: it["key"]) if task == "easy" else (lambda it: it["family"])
        groups = sorted({group(it) for it in pool})
        for g in rng.sample(groups, PER_TASK):
            it = rng.choice([x for x in pool if group(x) == g])
            out.append({"id": it["id"], "task": task, "family": g})
    return out


def probe_items() -> list[dict]:
    """The 20 recorded items, joined to their full request/key records. Order: task, id."""
    if not ITEMS.exists():
        raise SystemExit("No data/items.json yet: run `probe.py items` first.")
    chosen = json.loads(ITEMS.read_text())["items"]
    full = {}
    for task in TASK_SETS:
        full.update({it["id"]: {**it, "task": task} for it in load(task)})
    # items.json's "family" is the ticket label for tickets, the question family otherwise
    return [{**full[c["id"]], "family": c["family"]} for c in chosen]


def cmd_items(args) -> int:
    if ITEMS.exists() and not args.fresh:
        print(f"{ITEMS.relative_to(ROOT)} already exists (use --fresh to re-pick):")
    else:
        save_json(ITEMS, {"seed": ITEM_SEED, "per_task": PER_TASK,
                          "source": "experiments/thinking/data + data/tickets.jsonl",
                          "items": pick_items()})
        print(f"wrote {ITEMS.relative_to(ROOT)}:")
    for it in json.loads(ITEMS.read_text())["items"]:
        print(f"  {it['id']:<7} {TASK_SETS[it['task']]:<17} {it['family']}")
    return 0


# --------------------------------------------------------------------------- enrich
def message_of(raw: dict | None) -> dict:
    raw = raw or {}
    return raw.get("result", {}).get("message", {}) if "result" in raw else raw


def enrich(rows: list[dict], config: str, items: list[dict]) -> list[dict]:
    by_id = {it["id"]: it for it in items}
    c = CONFIGS[config]
    for r in rows:
        it = by_id.get(r["id"], {})
        ok = r["status"] == "succeeded"
        msg = message_of(r.get("raw"))
        details = (msg.get("usage") or {}).get("output_tokens_details")
        stop = msg.get("stop_reason") if ok else None
        g = grade(it["task"], it, r["output_text"]) if ok and it else \
            {"parsed": None, "correct": False, "fell_for_trap": None}
        r.pop("label", None)
        r.update(config=config, model=c["model"], effort=c["effort"], family_model=c["family"],
                 task=it.get("task"), task_set=TASK_SETS.get(it.get("task")),
                 item_family=it.get("family"), expected=it.get("key"), **g,
                 stop_reason=stop, refused=stop == "refusal",
                 truncated=bool(ok and truncated("anthropic", r.get("raw"))),
                 thinking_field=details is not None and "thinking_tokens" in (details or {}),
                 thinking_tokens=r["reasoning_tokens"],
                 answer_tokens=r["output_tokens"] - r["reasoning_tokens"],
                 visible_working=bool(ok and it.get("task") != "easy"
                                      and visible_working(r["output_text"])))
    return rows


# --------------------------------------------------------------------------- sample
def sync_items(items: list[dict]) -> list[dict]:
    return [next(it for it in items if it["task"] == t) for t in SYNC_TASKS]


def cmd_sample(args) -> int:
    if not EffortProvider.api_key():
        print("set ANTHROPIC_API_KEY first")
        return 1
    items = probe_items()
    picks = sync_items(items)
    print(f"sync check: {len(picks)} requests per config ({', '.join(p['id'] for p in picks)}), "
          f"{len(args.configs)} configs in parallel...", flush=True)

    def run(config):
        provider = make(config)
        rows = enrich([provider.sync(it) for it in picks], config, items)
        write_jsonl(raw_path(config, "sync"), rows)
        bad = [r for r in rows if r["status"] != "succeeded"]
        msg = f"[{config}] {len(rows) - len(bad)}/{len(rows)} ok"
        if bad:
            msg += f"; first error: {str(bad[0]['error'])[:400]}"
        flags = [f"{r['id']}: {k}" for r in rows for k in ("refused", "truncated") if r.get(k)]
        flags += [f"{r['id']}: no thinking_tokens field in usage" for r in rows
                  if r["status"] == "succeeded" and not r["thinking_field"]]
        if flags:
            msg += "; " + "; ".join(flags)
        return msg

    with ThreadPoolExecutor(max_workers=len(args.configs)) as ex:
        for msg in ex.map(run, args.configs):
            print(msg, flush=True)
    print()
    return cmd_estimate(args)


# --------------------------------------------------------------------------- estimate
def build_estimate(configs) -> dict:
    items = probe_items()
    counts = {t: sum(it["task"] == t for it in items) for t in TASK_SETS}
    rows = []
    for config in configs:
        p = price_for(config)
        sync = read_jsonl(raw_path(config, "sync"))
        ok = {r["task"]: r for r in sync if r["status"] == "succeeded"}
        if set(SYNC_TASKS) - set(ok):
            rows.append({"config": config, "batch_est": None, "ok": len(ok), "sampled": len(sync)})
            continue
        heavy, light = ok["compute"], ok["harder"]
        n_heavy = counts["compute"]
        n_light = len(items) - n_heavy
        est_in = statistics.mean(r["input_tokens"] for r in ok.values()) * len(items)
        est_out = heavy["output_tokens"] * n_heavy + light["output_tokens"] * n_light
        rows.append({
            "config": config, "ok": len(ok), "sampled": len(sync),
            "harder_out": light["output_tokens"], "harder_think": light["thinking_tokens"],
            "harder_correct": light["correct"], "compute_out": heavy["output_tokens"],
            "compute_think": heavy["thinking_tokens"], "compute_correct": heavy["correct"],
            "latency_max": max(r["latency_s"] for r in ok.values()),
            "truncated": sum(r["truncated"] for r in ok.values()),
            "refused": sum(r["refused"] for r in ok.values()),
            "sync_cost": sum(cost(r["input_tokens"], r["output_tokens"], p["standard"])
                             for r in ok.values()),
            "batch_est": cost(est_in, est_out, p["batch"]),
            "batch_cap": cost(est_in, MAX_TOKENS * len(items), p["batch"]),
        })
    done = [r for r in rows if r["batch_est"] is not None]
    return {"generated_at": now(), "rows": rows, "complete": len(done) == len(rows),
            "n_items": len(items),
            "batch_total": sum(r["batch_est"] for r in done),
            "batch_cap_total": sum(r["batch_cap"] for r in done),
            "sync_spent": sum(r["sync_cost"] for r in done)}


def print_estimate(est: dict) -> None:
    print(f"{'config':<13} {'ok':>4} {'trap out':>9} {'think':>7} {'ok?':>4} "
          f"{'compute out':>12} {'think':>7} {'ok?':>4} {'lat max':>8} {'batch est':>10}")
    for r in est["rows"]:
        if r["batch_est"] is None:
            print(f"{r['config']:<13} {'no complete sync sample':>30}")
            continue
        yn = lambda b: "yes" if b else "no"
        print(f"{r['config']:<13} {r['ok']:>2}/{r['sampled']:<1} {r['harder_out']:>9,} "
              f"{r['harder_think']:>7,} {yn(r['harder_correct']):>4} {r['compute_out']:>12,} "
              f"{r['compute_think']:>7,} {yn(r['compute_correct']):>4} {r['latency_max']:>7.1f}s "
              f"${r['batch_est']:>9.2f}")
    if not any(r["batch_est"] is not None for r in est["rows"]):
        print("\nNo complete sync sample for any config, so no estimate.")
        return
    print(f"\nEstimated batch cost, {est['n_items']} items x {len(est['rows'])} configs: "
          f"${est['batch_total']:.2f}")
    print(f"Hard ceiling if every request hit max_tokens={MAX_TOKENS:,}: "
          f"${est['batch_cap_total']:.2f}")
    print(f"Already spent on the sync check (list prices): ${est['sync_spent']:.2f}")
    if not est["complete"]:
        print("Estimate is INCOMPLETE: some configs have no complete sync sample.")


def cmd_estimate(args) -> int:
    est = build_estimate(args.configs)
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
    est = build_estimate(todo)
    print_estimate(est)
    if not est["complete"]:
        print("Run `sample` for the missing configs first.")
        return 1
    if est["batch_total"] > args.budget:
        print(f"\nEstimate ${est['batch_total']:.2f} is over the ${args.budget:.2f} budget. "
              "Not submitting.")
        return 1
    if not args.yes:
        answer = input(f"\nSubmit {len(todo)} batches of 20 (estimated "
                       f"${est['batch_total']:.2f})? [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Not submitted.")
            return 1
    items = probe_items()
    for config in todo:
        try:
            sub = make(config).submit(items)
        except Exception as e:
            print(f"[{config}] submission failed: {e!r}")
            continue
        state[config] = {"config": config, **CONFIGS[config], "status": "submitted",
                         "n": len(items), **sub}
        save_json(STATE, state)
        print(f"[{config}] submitted {sub['batch_id']} at {sub['submitted_at']}", flush=True)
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
                rows += [record("anthropic", st["model"], "batch", it["id"], "missing",
                                error=f"no result; batch ended as {status['status']}")
                         for it in items if it["id"] not in seen]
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
    import probe_report
    probe_report.write_all()
    print((RESULTS / "summary.md").read_text())
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["items", "sample", "estimate", "submit", "poll", "report"])
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--budget", type=float, default=10.0,
                    help="refuse to submit if the estimated batch cost exceeds this (USD)")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    ap.add_argument("--fresh", action="store_true", help="re-pick items / resubmit configs")
    ap.add_argument("--poll-interval", type=int, default=30)
    args = ap.parse_args()
    args.configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    bad = [c for c in args.configs if c not in CONFIGS]
    if bad:
        raise SystemExit(f"unknown config: {', '.join(bad)} (choose from {', '.join(CONFIGS)})")
    return {"items": cmd_items, "sample": cmd_sample, "estimate": cmd_estimate,
            "submit": cmd_submit, "poll": cmd_poll, "report": cmd_report}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
