"""Offline dry run: no network, no keys.

    python experiments/caching/checks/offline_dryrun.py

1. Builds every request of all 10 arms (and the sync sample) with the SDK clients stubbed
   out, and checks what would be sent: 1,000 per arm, the prefix identical within a cached
   arm and different between arms, unique per request in controls, identical length
   everywhere, cache_control / prompt_cache_key / cachedContent only where intended, the
   ticket after the prefix, output caps and thinking settings as in the first run.
2. Pushes synthetic provider responses through the real parsing code (providers.py
   _fields / _batch_record, run.enrich), then summarize.build and checks/verify_totals.py,
   and checks a few costs by hand.
"""
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path.insert(0, str(EXP))

import arms  # noqa: E402  (puts the repo root on sys.path)
import providers  # noqa: E402

for cls in (providers.AnthropicProvider, providers.OpenAIProvider, providers.GeminiProvider):
    cls.__init__ = lambda self, model: setattr(self, "model", model)   # no SDK client

import run  # noqa: E402
import summarize  # noqa: E402
from arms import ARMS, make, prefix  # noqa: E402
from dataset import load_or_create  # noqa: E402

tickets = load_or_create(run.DATA, 1000)
NONCE = "dryrun01"
fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


def sys_text(prov, req):
    if prov == "anthropic":
        return req["system"][0]["text"]
    if prov == "openai":
        return req["messages"][0]["content"]
    return ((req["request"].get("systemInstruction") or {}).get("parts") or [{}])[0].get("text")


def build(prov, arm):
    p = make(prov, "m", NONCE, arm, **({"cache_name": "cachedContents/x"} if prov == "gemini" else {}))
    if prov == "anthropic":
        return [p._params(t) for t in tickets]
    if prov == "openai":
        return [p._body(t) for t in tickets]
    return [p.file_line(t) for t in tickets]


# ---------------------------------------------------------------- 1. payloads
lengths, firsts = set(), {}
for prov, defs in ARMS.items():
    for arm, cfg in defs.items():
        reqs = build(prov, arm)
        tag = f"{prov}/{arm}"
        check(len(reqs) == 1000, f"{tag}: {len(reqs)} requests")
        texts = [sys_text(prov, r) for r in reqs]
        if cfg["cache"] == "explicit":
            check(all(t is None for t in texts), f"{tag}: system text sent alongside the cache")
            check(all(r["request"].get("cachedContent") == "cachedContents/x" for r in reqs),
                  f"{tag}: cachedContent missing")
            texts = [prefix(arms.code(NONCE, "gemini", arm))]    # what create_cache stores
        elif prov == "gemini":
            check(all("cachedContent" not in r["request"] for r in reqs), f"{tag}: stray cachedContent")
        if cfg["shared"]:
            check(len(set(texts)) == 1, f"{tag}: prefix not identical across requests")
        else:
            check(len(set(texts)) == 1000, f"{tag}: control prefixes not all unique")
            check(len({t[:26] for t in texts}) == 1000, f"{tag}: control requests share a start")
        lengths |= {len(t) for t in texts}
        firsts[tag] = texts[0]
        check(all(t.startswith("Reference code: ") and t.endswith(arms.GUIDELINES) for t in texts),
              f"{tag}: prefix layout")
        if prov == "anthropic":
            cc = [r["system"][0].get("cache_control") for r in reqs]
            want = None if cfg["cache"] is None else {"type": "ephemeral", "ttl": cfg["cache"]}
            check(all(c == want for c in cc), f"{tag}: cache_control {cc[0]} != {want}")
            check(all(r["max_tokens"] == 16 for r in reqs), f"{tag}: max_tokens")
            check(all(r["messages"][0]["content"] == f"Ticket: {t['text']}" for r, t in zip(reqs, tickets)),
                  f"{tag}: user message")
        if prov == "openai":
            keys = {r.get("prompt_cache_key") for r in reqs}
            check(keys == ({None} if cfg["cache"] is None else {keys.copy().pop()}) and
                  (cfg["cache"] is None or None not in keys), f"{tag}: prompt_cache_key {keys}")
            check(all(r["reasoning_effort"] == "none" and r["max_completion_tokens"] == 32 for r in reqs),
                  f"{tag}: reasoning/max tokens")
        if prov == "gemini":
            gc = reqs[0]["request"]["generationConfig"]
            check(gc == {"maxOutputTokens": 1024, "thinkingConfig": {"thinkingLevel": "LOW"}},
                  f"{tag}: generationConfig {gc}")
            check([r["key"] for r in reqs] == [t["id"] for t in tickets], f"{tag}: keys")
check(len(lengths) == 1, f"prefix lengths differ between arms: {sorted(lengths)}")
shared = [v for k, v in firsts.items() if not k.endswith("/control")]
check(len(set(shared)) == len(shared), "two cached arms share a prefix")
k1 = make("openai", "m", NONCE, "cache").cache_key()
k2 = make("openai", "m", NONCE, "prewarm").cache_key()
check(k1 != k2, "openai arms share a prompt_cache_key")
sync_p = make("anthropic", "m", NONCE, "sync")._params(tickets[0])
check(sync_p["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "5m"}, "sync TTL")
check(sync_p["system"][0]["text"] not in shared, "sync sample shares a prefix with an arm")
print(f"payloads: 10 arms x 1,000 built; prefix {lengths.pop():,} chars in every arm")

# ---------------------------------------------------------------- 2. synthetic results
rng = random.Random(5)
PRE = {"anthropic": 5400, "openai": 5150, "gemini": 4900}
TICK = 30


def fake(prov, arm, i, label):
    cfg = ARMS[prov].get(arm, {"cache": arms.SYNC_CACHE[prov], "shared": True})
    hit = cfg["cache"] is not None and (i > 0 and rng.random() < 0.8)
    if prov == "anthropic":
        ttl = cfg["cache"]
        w = 0 if (hit or ttl is None) else PRE[prov]
        u = {"input_tokens": TICK + (PRE[prov] if ttl is None else 0),
             "cache_read_input_tokens": PRE[prov] if hit else 0,
             "cache_creation_input_tokens": w,
             "cache_creation": {"ephemeral_5m_input_tokens": w if ttl == "5m" else 0,
                                "ephemeral_1h_input_tokens": w if ttl == "1h" else 0},
             "output_tokens": 2}
        from anthropic.types import Message
        msg = Message.model_validate({"id": f"msg_{i}", "type": "message", "role": "assistant",
                                      "model": "m", "content": [{"type": "text", "text": label}],
                                      "stop_reason": "end_turn", "usage": u})
        return providers.AnthropicProvider._fields(msg)
    if prov == "openai":
        c = (PRE[prov] // 128) * 128 if hit else 0
        return providers.OpenAIProvider._fields({"id": f"c{i}", "choices": [{"message": {"content": label}}],
            "usage": {"prompt_tokens": PRE[prov] + TICK, "completion_tokens": 2,
                      "prompt_tokens_details": {"cached_tokens": c, "cache_write_tokens": 0}}})
    return {"usageMetadata": {"promptTokenCount": PRE[prov] + TICK,
                              "cachedContentTokenCount": PRE[prov] if (hit or cfg["cache"] == "explicit") else 0,
                              "candidatesTokenCount": 1, "thoughtsTokenCount": 40},
            "candidates": [{"content": {"parts": [{"text": label}]}}]}


with tempfile.TemporaryDirectory() as td:
    rd = Path(td)
    st = {"nonce": NONCE, "batches": {}, "sync": {}}
    for prov, defs in ARMS.items():
        g = make(prov, "m", NONCE, "control")
        for arm in [*defs, "sync"]:
            rows = []
            for i, t in enumerate(tickets[:20] if arm == "sync" else tickets):
                lab = t["label"] if rng.random() < 0.95 else "general"
                f = fake(prov, arm, i, lab)
                mode = "sync" if arm == "sync" else "batch"
                if prov == "gemini":
                    r = g._batch_record(t["id"], f)
                    r["mode"] = mode
                else:
                    r = providers.record(prov, "m", mode, t["id"], "succeeded", **f)
                if mode == "sync":
                    r["latency_s"] = 0.5
                rows.append(r)
            rows = run.enrich(rows, prov, arm, tickets)
            name = "sync" if arm == "sync" else f"{arm}_batch"
            run.write_jsonl(rd / "raw" / prov / f"{name}.jsonl", rows)
            if arm == "sync":
                st["sync"][prov] = {"started_at": "2026-12-09T10:00:00+00:00",
                                    "ended_at": "2026-12-09T10:00:20+00:00", "n": 20}
                continue
            counts = {"anthropic": {"succeeded": 1000}, "openai": {"completed": 1000, "total": 1000},
                      "gemini": {"successful_count": 1000}}[prov]
            st["batches"][f"{prov}/{arm}"] = {"batch_id": f"b-{prov}-{arm}", "status": "done",
                "submitted_at": "2026-12-09T10:01:00+00:00", "completed_at": "2026-12-09T10:05:30+00:00",
                "final_status": "ended", "counts": counts, "model": "m", "arm": arm, "n": 1000}
            if defs[arm]["prewarm"]:
                w = providers.record(prov, "m", "sync", "warmup", "succeeded", **fake(prov, arm, 0, "general"))
                run.write_jsonl(rd / "raw" / prov / f"{arm}_prewarm.jsonl", run.enrich([w], prov, arm, tickets))
                st["batches"][f"{prov}/{arm}"]["prewarm"] = {"at": "2026-12-09T10:00:59+00:00"}
    st["gemini_cache"] = {"name": "cachedContents/x", "created_at": "2026-12-09T10:00:50+00:00",
                          "deleted_at": "2026-12-09T11:00:50+00:00",
                          "raw": {"usage_metadata": {"total_token_count": PRE["gemini"]}}}
    (rd / "state.json").write_text(json.dumps(st))

    md = summarize.build(rd)
    (rd / "summary.md").write_text(md)
    c = summarize.collect(rd)
    d = c["data"]
    # hand checks
    a5 = d["anthropic"]["arms"]["cache-5m"]["tokens"]
    hand = (a5["input_uncached"] * 0.5 + a5["cache_read"] * 0.05 + a5["cache_write_5m"] * 0.625
            + a5["output"] * 2.5) / 1e6
    check(abs(hand - d["anthropic"]["arms"]["cache-5m"]["costs"]["batch"]) < 1e-12, "anthropic 5m cost")
    ctrl = d["anthropic"]["arms"]["control"]["costs"]
    check(abs(ctrl["batch"] - (1000 * (PRE["anthropic"] + TICK) * 0.5 + 2000 * 2.5) / 1e6) < 1e-12,
          "anthropic control cost")
    check(abs(ctrl["std_uncached"] - 2 * ctrl["batch"]) < 1e-12, "control = half of standard")
    ge = d["gemini"]["arms"]["explicit"]
    check(ge["hit_requests"] == 1000 and abs(ge["prefix_share"] - 1) < 1e-9, "gemini explicit hits")
    check(abs(ge["costs"]["batch_2027"] - 2 * ge["costs"]["batch"]) < 1e-12, "gemini 2027 = 2x promo")
    side = ge["side"]["promo"]
    check(abs(side - (4900 * 0.75 + 4900 * 1.0 * 0.5) / 1e6) < 1e-12, f"gemini explicit side cost {side}")
    check(d["anthropic"]["prefix"] == PRE["anthropic"], "anthropic prefix size")
    pw = d["anthropic"]["arms"]["prewarm-1h"]["side"]["promo"]
    check(abs(pw - (TICK * 1.0 + PRE["anthropic"] * 2.0 + 2 * 5.0) / 1e6) < 1e-12,
          f"anthropic pre-warm side cost {pw}")
    check(d["openai"]["arms"]["prewarm"]["side"]["promo"] > 0, "openai pre-warm side cost")
    check(d["openai"]["prefix"] is None or d["openai"]["prefix"] > 5000, "openai prefix approx")
    check(d["anthropic"]["sync"]["hit_requests"] > 10, "sync sample hits")
    check("Billed amounts" in md and "computed from usage" in md, "summary sections")
    # the estimate and gate run on the synthetic sync sample
    sample = {p: run.read_jsonl(rd / "raw" / p / "sync.jsonl") for p in ARMS}
    est = run.estimate(sample)
    check(est["rows"][0]["measured_tokens"], "estimate uses measured tokens")
    check(run.gate(sample) == [], f"gate on good sample: {run.gate(sample)}")
    vt = subprocess.run([sys.executable, str(HERE / "verify_totals.py"), str(rd)],
                        capture_output=True, text=True)
    check(vt.returncode == 0, "verify_totals failed:\n" + vt.stdout + vt.stderr)
    print(vt.stdout.strip().splitlines()[-1])

print("RESULT:", "PASS" if not fails else "FAIL")
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
