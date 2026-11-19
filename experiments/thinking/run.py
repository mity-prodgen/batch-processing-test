"""Thinking-effort experiment: 7 configs x 2 tasks through each provider's batch API.

    python experiments/thinking/run.py sample      # 20 sync requests per config x task, then the estimate
    python experiments/thinking/run.py estimate    # reprint the estimate from the saved sync samples
    python experiments/thinking/run.py submit      # asks before submitting; refuses over --budget
    python experiments/thinking/run.py poll        # wait for batches, download results, write the report
    python experiments/thinking/run.py report      # rebuild summary.md / details.md / results.csv offline

Common flags: --configs gemini-low,gpt-high   --tasks easy,hard,harder,compute
Batch ids live in results/state.json, so `poll` can be interrupted and rerun.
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
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

import yaml  # noqa: E402

from configs import CONFIGS, PROVIDER_CLASSES, make  # noqa: E402
from providers import now, record  # noqa: E402
from report import cost  # noqa: E402  (the original harness's pricing helper)
from tasks import TASKS, TRAP_TASKS, grade, load, truncated  # noqa: E402

RESULTS = HERE / "results"
RAW = RESULTS / "raw"
STATE = RESULTS / "state.json"
ESTIMATE = RESULTS / "estimate.json"
SAMPLE_SEED = 123


def prices() -> dict:
    return yaml.safe_load((ROOT / "prices.yaml").read_text())


def model_for(config: str) -> str:
    return prices()[CONFIGS[config]["provider"]]["model"]


def raw_path(config: str, task: str, mode: str) -> Path:
    return RAW / config / f"{task}_{mode}.jsonl"


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, default=str) + "\n" for r in rows))


def load_state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(state: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2) + "\n")


def sample_items(task: str, n: int) -> list[dict]:
    """The same seeded random sample for every config, so low/high can be compared."""
    items = load(task)
    return random.Random(SAMPLE_SEED).sample(items, n)


def enrich(rows: list[dict], config: str, task: str, items: list[dict]) -> list[dict]:
    """Add task, config, key, grade, truncation and the thinking/answer token split."""
    by_id = {it["id"]: it for it in items}
    c = CONFIGS[config]
    for r in rows:
        it = by_id.get(r["id"], {})
        ok = r["status"] == "succeeded"
        g = grade(task, it, r["output_text"]) if ok and it else \
            {"parsed": None, "correct": False, "fell_for_trap": False if task in TRAP_TASKS else None}
        r.pop("label", None)          # the original ticket parser's field; superseded by `parsed`
        r.update(config=config, setting=c["setting"], task=task, expected=it.get("key"),
                 intuitive=it.get("intuitive"), family=it.get("family"), **g,
                 truncated=bool(ok and truncated(c["provider"], r.get("raw"))),
                 thinking_tokens=r["reasoning_tokens"],
                 answer_tokens=r["output_tokens"] - r["reasoning_tokens"])
    return rows


def parse_list(value: str, allowed, what: str) -> list[str]:
    out = [v.strip() for v in value.split(",") if v.strip()]
    bad = [v for v in out if v not in allowed]
    if bad:
        raise SystemExit(f"unknown {what}: {', '.join(bad)} (choose from {', '.join(allowed)})")
    return out


def has_key(config: str) -> bool:
    return bool(PROVIDER_CLASSES[CONFIGS[config]["provider"]].api_key())


# --------------------------------------------------------------------------- sample
def cmd_sample(args) -> int:
    jobs = [(c, t) for c in args.configs for t in args.tasks]
    skipped = sorted({c for c, _ in jobs if not has_key(c)})
    for c in skipped:
        cls = PROVIDER_CLASSES[CONFIGS[c]["provider"]]
        print(f"[{c}] skipped: set {' or '.join(cls.env_keys)}")
    jobs = [(c, t) for c, t in jobs if c not in skipped]
    if not jobs:
        return 1

    def run(job):
        config, task = job
        provider = make(config, model_for(config))
        items = sample_items(task, args.sync_n)
        rows = [provider.sync(it) for it in items]
        rows = enrich(rows, config, task, items)
        write_jsonl(raw_path(config, task, "sync"), rows)
        bad = [r for r in rows if r["status"] != "succeeded"]
        msg = f"[{config}/{task}] {len(rows) - len(bad)}/{len(rows)} ok"
        if bad:
            msg += f"; first error: {str(bad[0]['error'])[:300]}"
        return msg

    print(f"running {args.sync_n} sync requests for each of {len(jobs)} config x task pairs "
          "(pairs in parallel, requests within a pair sequential)...", flush=True)
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        for msg in ex.map(run, jobs):
            print(msg, flush=True)
    print()
    return cmd_estimate(args)


# --------------------------------------------------------------------------- estimate
def build_estimate(configs, tasks) -> dict:
    p = prices()
    rows = []
    for config in configs:
        price = p[CONFIGS[config]["provider"]]
        for task in tasks:
            sync = read_jsonl(raw_path(config, task, "sync"))
            ok = [r for r in sync if r["status"] == "succeeded"]
            n = len(load(task))
            if not ok:
                rows.append({"config": config, "task": task, "n": n, "sampled": len(sync),
                             "ok": 0, "batch_est": None})
                continue
            mean_in = statistics.mean(r["input_tokens"] for r in ok)
            outs = sorted(r["output_tokens"] for r in ok)
            mean_out = statistics.mean(outs)
            p90_out = outs[min(len(outs) - 1, int(0.9 * len(outs)))]
            lat = [r["latency_s"] for r in ok]
            rows.append({
                "config": config, "task": task, "n": n, "sampled": len(sync), "ok": len(ok),
                "mean_in": mean_in, "mean_out": mean_out, "p90_out": p90_out,
                "mean_thinking": statistics.mean(r["thinking_tokens"] for r in ok),
                "max_out": outs[-1],
                "truncated": sum(r["truncated"] for r in ok),
                "sample_accuracy": sum(r["correct"] for r in ok) / len(ok),
                "latency_median": statistics.median(lat), "latency_max": max(lat),
                "sync_cost": sum(cost(r["input_tokens"], r["output_tokens"], price["standard"])
                                 for r in ok),
                "batch_est": cost(mean_in * n, mean_out * n, price["batch"]),
                "batch_est_p90": cost(mean_in * n, p90_out * n, price["batch"]),
            })
    done = [r for r in rows if r["batch_est"] is not None]
    return {
        "generated_at": now(), "rows": rows,
        "complete": len(done) == len(rows),
        "batch_total": sum(r["batch_est"] for r in done),
        "batch_total_p90": sum(r["batch_est_p90"] for r in done),
        "sync_spent": sum(r["sync_cost"] for r in done),
    }


def print_estimate(est: dict) -> None:
    print(f"{'config':<14} {'task':<5} {'ok':>6} {'acc':>5} {'in/req':>7} {'out/req':>8} "
          f"{'think/req':>9} {'p90 out':>8} {'max out':>8} {'trunc':>5} {'lat med':>8} "
          f"{'batch est':>10} {'@p90':>9}")
    for r in est["rows"]:
        if r["batch_est"] is None:
            print(f"{r['config']:<14} {r['task']:<5} {'no sync sample yet':>30}")
            continue
        print(f"{r['config']:<14} {r['task']:<5} {r['ok']:>3}/{r['sampled']:<2} "
              f"{100 * r['sample_accuracy']:>4.0f}% {r['mean_in']:>7.0f} {r['mean_out']:>8.0f} "
              f"{r['mean_thinking']:>9.0f} {r['p90_out']:>8} {r['max_out']:>8} {r['truncated']:>5} "
              f"{r['latency_median']:>7.2f}s ${r['batch_est']:>9.4f} ${r['batch_est_p90']:>8.4f}")
    print(f"\nEstimated batch cost, all pairs above: ${est['batch_total']:.2f} "
          f"(${est['batch_total_p90']:.2f} if every request used the sample's p90 output)")
    print(f"Already spent on sync samples: ${est['sync_spent']:.4f}")
    if not est["complete"]:
        print("Estimate is INCOMPLETE: some config x task pairs have no sync sample.")


def cmd_estimate(args) -> int:
    est = build_estimate(args.configs, args.tasks)
    ESTIMATE.parent.mkdir(parents=True, exist_ok=True)
    ESTIMATE.write_text(json.dumps(est, indent=2) + "\n")
    print_estimate(est)
    return 0


# --------------------------------------------------------------------------- submit
def cmd_submit(args) -> int:
    state = load_state()
    jobs = [(c, t) for c in args.configs for t in args.tasks
            if f"{c}/{t}" not in state or args.fresh]
    if not jobs:
        print("everything selected is already submitted; use `poll` (or --fresh to resubmit).")
        return 0
    est = build_estimate(sorted({c for c, _ in jobs}), sorted({t for _, t in jobs}))
    est["rows"] = [r for r in est["rows"] if (r["config"], r["task"]) in set(jobs)]
    missing = [f"{r['config']}/{r['task']}" for r in est["rows"] if r["batch_est"] is None]
    if missing:
        print("No sync sample (so no estimate) for: " + ", ".join(missing))
        print("Run `sample` for these first.")
        return 1
    est["batch_total"] = sum(r["batch_est"] for r in est["rows"])
    est["batch_total_p90"] = sum(r["batch_est_p90"] for r in est["rows"])
    print_estimate(est)
    if est["batch_total"] > args.budget:
        print(f"\nEstimate ${est['batch_total']:.2f} exceeds the ${args.budget:.2f} budget. "
              "Not submitting. Raise --budget only if you mean to.")
        return 1
    if not args.yes:
        answer = input(f"\nSubmit {len(jobs)} batches (estimated ${est['batch_total']:.2f})? [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Not submitted.")
            return 1
    for config, task in jobs:
        if not has_key(config):
            print(f"[{config}/{task}] skipped: no API key")
            continue
        model = model_for(config)
        provider = make(config, model)
        items = load(task)
        try:
            sub = provider.submit(items)
        except Exception as e:
            print(f"[{config}/{task}] submission failed: {e!r}")
            continue
        state[f"{config}/{task}"] = {"config": config, "task": task, "model": model,
                                     "provider": CONFIGS[config]["provider"],
                                     "status": "submitted", "n": len(items), **sub}
        save_state(state)
        print(f"[{config}/{task}] submitted {sub['batch_id']} at {sub['submitted_at']}", flush=True)
    return 0


# --------------------------------------------------------------------------- poll
def cmd_poll(args) -> int:
    state = load_state()
    active = {k: st for k, st in state.items()
              if st["status"] != "done" and st["config"] in args.configs and st["task"] in args.tasks}
    providers = {k: make(st["config"], st["model"]) for k, st in active.items()}
    try:
        while active:
            for key in list(active):
                st, provider = active[key], providers[key]
                try:
                    status = provider.poll(st["batch_id"])
                except Exception as e:
                    print(f"[{time.strftime('%H:%M:%S')}] {key}: poll failed ({e!r}), will retry")
                    continue
                print(f"[{time.strftime('%H:%M:%S')}] {key}: {status['status']} {status['counts']}",
                      flush=True)
                if not status["done"]:
                    continue
                items = load(st["task"])
                rows = provider.fetch(st["batch_id"], items)
                seen = {r["id"] for r in rows}
                rows += [record(st["provider"], st["model"], "batch", it["id"], "missing",
                                error=f"no result returned; batch ended as {status['status']}")
                         for it in items[:st["n"]] if it["id"] not in seen]
                rows.sort(key=lambda r: r["id"])
                write_jsonl(raw_path(st["config"], st["task"], "batch"),
                            enrich(rows, st["config"], st["task"], items))
                st.update(status="done", final_status=status["status"], counts=status["counts"],
                          observed_done_at=now(), completed_at=status["completed_at"] or now(),
                          completed_at_source="provider" if status["completed_at"] else "local clock")
                save_state(state)
                del active[key]
                print(f"    {key}: saved {len(rows)} results "
                      f"({sum(r['status'] == 'succeeded' for r in rows)} succeeded)", flush=True)
            if active:
                time.sleep(args.poll_interval)
    except KeyboardInterrupt:
        print("\nInterrupted; batches keep running. Rerun `poll` to resume.")
        return 130
    return cmd_report(args)


def cmd_report(args) -> int:
    import analyze
    analyze.write_all(RESULTS)
    print((RESULTS / "summary.md").read_text())
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["sample", "estimate", "submit", "poll", "report"])
    ap.add_argument("--configs", default=",".join(CONFIGS))
    ap.add_argument("--tasks", default=",".join(TASKS))
    ap.add_argument("--sync-n", type=int, default=20)
    ap.add_argument("--budget", type=float, default=25.0,
                    help="refuse to submit if the estimated batch cost exceeds this (USD)")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    ap.add_argument("--fresh", action="store_true", help="resubmit pairs already in state.json")
    ap.add_argument("--poll-interval", type=int, default=30)
    args = ap.parse_args()
    args.configs = parse_list(args.configs, list(CONFIGS), "config")
    args.tasks = parse_list(args.tasks, TASKS, "task")
    return {"sample": cmd_sample, "estimate": cmd_estimate, "submit": cmd_submit,
            "poll": cmd_poll, "report": cmd_report}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
