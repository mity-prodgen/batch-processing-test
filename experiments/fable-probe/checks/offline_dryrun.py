"""Offline check of the probe: no API calls.

    python experiments/fable-probe/checks/offline_dryrun.py

1. Builds the 120 Message Batches requests exactly as `submit` would and checks each one:
   model id, output_config.effort, no `thinking` field, max_tokens 32,000, valid custom_id,
   20 unique ids per config, the same ids as data/items.json.
2. Runs synthetic API responses (parsed with the SDK's Message type, through the real
   `_fields` and `enrich`) into a temporary results folder, including a refusal, a
   max_tokens truncation, an errored request and a response without a thinking-token
   count, then builds the report and runs verify_totals on it. Checks the flags, the
   ratios and that verify_totals passes, then that it fails after one row is tampered with.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent
sys.path.insert(0, str(PROBE))
sys.path.insert(0, str(HERE))

import anthropic  # noqa: E402
from anthropic.types import Message  # noqa: E402

import probe  # noqa: E402
import probe_report  # noqa: E402
import verify_totals  # noqa: E402

failures = []


def check(cond, what):
    if not cond:
        failures.append(what)
        print("FAIL", what)


# ------------------------------------------------------------------ 1. request payloads
items = probe.probe_items()
ids = sorted(json.loads(probe.ITEMS.read_text())["items"][i]["id"] for i in range(20))
check(len(items) == 20 and sorted(i["id"] for i in items) == ids, "20 items load from items.json")
for config, c in probe.CONFIGS.items():
    prov = probe.make(config)
    reqs = [{"custom_id": it["id"], "params": prov._params(it)} for it in items]
    check(len({r["custom_id"] for r in reqs}) == 20, f"{config}: 20 unique custom_ids")
    for r in reqs:
        p = r["params"]
        check(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", r["custom_id"]), f"{config}: custom_id {r['custom_id']}")
        check(p["model"] == c["model"], f"{config}: model")
        check(p["output_config"] == {"effort": c["effort"]}, f"{config}: effort")
        check("thinking" not in p and "temperature" not in p, f"{config}: no thinking/temperature")
        check(p["max_tokens"] == 32_000, f"{config}: max_tokens")
        check(p["messages"][0]["role"] == "user" and p["system"], f"{config}: prompt")
print(f"payloads: 6 configs x 20 requests built; example params for fable-low / {items[0]['id']}:")
print("  " + json.dumps({k: v for k, v in probe.make('fable-low')._params(items[0]).items()
                         if k != "system"})[:300])


# ------------------------------------------------------------------ 2. synthetic run
def fake_message(model, item, thinking, answer_tokens, stop="end_turn", details=True):
    if item["task"] == "easy":
        text = item["key"]
    else:
        text = f"ANSWER: {item['key']}"
    usage = {"input_tokens": 100 + len(item["user"]) // 4, "output_tokens": thinking + answer_tokens}
    if details:
        usage["output_tokens_details"] = {"thinking_tokens": thinking}
    content = [{"type": "thinking", "thinking": "", "signature": "sig"}]
    if stop != "refusal":
        content.append({"type": "text", "text": text})
    return Message.model_validate({
        "id": "msg_x", "type": "message", "role": "assistant", "model": model,
        "content": content, "stop_reason": stop, "stop_sequence": None, "usage": usage})


tmp = Path(tempfile.mkdtemp(prefix="probe-dryrun-"))
(tmp / "raw").mkdir()
probe.RESULTS, probe.RAW, probe.STATE = tmp, tmp / "raw", tmp / "state.json"
probe_report.RESULTS, probe_report.STATE = tmp, tmp / "state.json"
verify_totals.RAW = tmp / "raw"
_orig_recompute_state = verify_totals.PROBE
base = {"low": 1000, "medium": 2000, "high": 4000}
state = {}
for config, c in probe.CONFIGS.items():
    scale = 3 if c["family"] == "fable" else 1      # Fable thinks 3x Opus in this fake run
    rows = []
    for k, it in enumerate(items):
        th = base[c["effort"]] * scale * (5 if it["task"] == "compute" else 1)
        stop, details = "end_turn", True
        if config == "fable-high" and k == 0:
            stop = "refusal"
        if config == "opus-low" and k == 1:
            stop = "max_tokens"
        if config == "opus-medium" and k == 2:
            details = False
        if config == "fable-low" and k == 3:
            rows.append(probe.record("anthropic", c["model"], "batch", it["id"], "errored",
                                     error={"type": "api_error"},
                                     raw={"custom_id": it["id"], "result": {"type": "errored"}}))
            continue
        msg = fake_message(c["model"], it, th, 20, stop, details)
        fields = probe.EffortProvider._fields(msg)
        fields["raw"] = msg.model_dump(mode="json")
        rows.append(probe.record("anthropic", c["model"], "batch", it["id"], "succeeded", **fields))
    probe.write_jsonl(probe.raw_path(config, "batch"), probe.enrich(rows, config, items))
    n_err = sum(r["status"] == "errored" for r in rows)
    state[config] = {"batch_id": f"msgbatch_{config}", "status": "done", "final_status": "ended",
                     "submitted_at": "2026-12-02T10:00:00+00:00",
                     "completed_at": "2026-12-02T10:07:30+00:00", "completed_at_source": "provider",
                     "counts": {"processing": 0, "succeeded": 20 - n_err, "errored": n_err,
                                "canceled": 0, "expired": 0}}
probe.save_json(probe.STATE, state)

# verify_totals reads state.json from PROBE/results; point it at the temp folder too.
_orig = verify_totals.recompute


def recompute_tmp():
    real_probe = verify_totals.PROBE
    fake = tmp / "probe"
    (fake / "results").mkdir(parents=True, exist_ok=True)
    (fake / "data").mkdir(exist_ok=True)
    (fake / "results" / "state.json").write_text((tmp / "state.json").read_text())
    (fake / "data" / "items.json").write_text(probe.ITEMS.read_text())
    verify_totals.PROBE = fake
    try:
        return _orig()
    finally:
        verify_totals.PROBE = real_probe


verify_totals.recompute = recompute_tmp
probe_report.write_all()
summary = (tmp / "summary.md").read_text()
cs = probe_report.collect()

check(cs["fable-high"]["refused"] == 1, "refusal counted")
check(cs["opus-low"]["truncated"] == 1, "truncation counted")
check(cs["opus-medium"]["no_thinking_field"] == 1, "missing thinking count flagged")
check(cs["fable-low"]["failed"] == 1, "errored request counted")
check(cs["fable-high"]["correct"] == 19 and cs["opus-low"]["correct"] == 20, "grading of fake answers")
check("RESULT: PASS" in summary, "verify_totals passes on consistent data")
check("| Fable medium ÷ Opus medium | 3.00× |" in summary.replace("3.0×", "3.00×")
      or "Fable medium ÷ Opus medium | 3." in summary, "thinking ratio 3x at medium")
# opus-medium has one row with no thinking count (counted as 0), so 78,000 vs 160,000 = -51%
check("| Opus 5.5 | high → medium | -51% |" in summary, "Opus high→medium step is -51%")
check("opus-medium: 1 without a thinking-token count" in summary, "flag lists only non-zero problems")
check("7m 30s" in summary, "turnaround")
check(summary.count("`t-") >= 5 and "`c-042`" in summary, "item ids listed")

# tamper with one row's harness-side output count; verify_totals must catch it
path = probe.raw_path("opus-high", "batch")
rows = probe.read_jsonl(path)
rows[5]["output_tokens"] += 1
probe.write_jsonl(path, rows)
lines = verify_totals.run(probe_report.collect())
check(not verify_totals.run.ok and any("MISMATCH" in l for l in lines), "verify_totals catches a tampered row")

print("\n".join(l for l in summary.splitlines()[:60]))
print(f"\n(temp results in {tmp})")
print("\nOFFLINE DRY RUN:", "PASS" if not failures else f"FAIL ({len(failures)})")
sys.exit(1 if failures else 0)
