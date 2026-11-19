"""Offline: build every batch request via the real submit() with the network calls stubbed.

Checks request counts, ids, prompts, thinking settings and output caps for all
config x task pairs. Uses dummy API keys; nothing leaves the machine.

    python experiments/thinking/checks/offline_payloads.py
"""
import json, os, sys, types
from collections import Counter
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[3])
sys.path[:0] = [ROOT, ROOT + "/experiments/thinking"]
for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
    os.environ[k] = "dummy-offline"
import yaml
from configs import CONFIGS, make
from tasks import TASKS, load, HARD_SYSTEM
from providers import SYSTEM_PROMPT
prices = yaml.safe_load(open(ROOT + "/prices.yaml"))
NS = types.SimpleNamespace
problems, summary = [], []
for config, c in CONFIGS.items():
    p = make(config, prices[c["provider"]]["model"])
    for task in TASKS:
        items = load(task)
        cap = {}
        if c["provider"] == "anthropic":
            p.client.messages.batches.create = lambda **kw: (cap.update(kw), NS(id="b", created_at=None))[1]
            p.submit(items)
            reqs = [(r["custom_id"], r["params"]) for r in cap["requests"]]
            size = len(json.dumps(cap["requests"]))
            for cid, prm in reqs:
                th = prm.get("thinking")
                if th and not (1024 <= th["budget_tokens"] < prm["max_tokens"]): problems.append(f"{config} budget")
                if bool(th) != bool(c["kw"]["budget"]): problems.append(f"{config} thinking flag")
            sysp = {prm["system"] for _, prm in reqs}; setting = {json.dumps(prm.get("thinking")) for _, prm in reqs}
            mx = {prm["max_tokens"] for _, prm in reqs}
        elif c["provider"] == "openai":
            p.client.files.create = lambda **kw: (cap.update(file=kw["file"][1]), NS(id="f"))[1]
            p.client.batches.create = lambda **kw: (cap.update(kw), NS(id="b", created_at=None))[1]
            p.submit(items)
            lines = [json.loads(l) for l in cap["file"].decode().splitlines()]
            reqs = [(l["custom_id"], l["body"]) for l in lines]
            size = len(cap["file"])
            sysp = {b["messages"][0]["content"] for _, b in reqs}; setting = {b["reasoning_effort"] for _, b in reqs}
            mx = {b["max_completion_tokens"] for _, b in reqs}
            if cap["endpoint"] != "/v1/chat/completions" or any(l["url"] != cap["endpoint"] for l in lines): problems.append(f"{config} endpoint")
        else:
            p.client.batches.create = lambda **kw: (cap.update(kw), NS(name="b", create_time=None))[1]
            p.submit(items)
            reqs = [(r["metadata"]["key"], r) for r in cap["src"]]
            size = len(json.dumps(cap["src"]))
            sysp = {r["config"]["system_instruction"] for _, r in reqs}
            setting = {r["config"]["thinking_config"]["thinking_level"] for _, r in reqs}
            mx = {r["config"]["max_output_tokens"] for _, r in reqs}
            if size > 20e6: problems.append(f"{config}/{task} inline payload {size} > 20MB")
        ids = [i for i, _ in reqs]
        if ids != [it["id"] for it in items] or len(set(ids)) != len(ids): problems.append(f"{config}/{task} ids")
        want = SYSTEM_PROMPT if task == "easy" else HARD_SYSTEM
        if sysp != {want}: problems.append(f"{config}/{task} system prompt {sysp}")
        summary.append(f"{config:14} {task:4} {len(reqs):5} reqs  setting={sorted(setting)}  max={sorted(mx)}  {size/1e3:7.0f} kB")
print("\n".join(summary))
print("problems:", problems or "none")
