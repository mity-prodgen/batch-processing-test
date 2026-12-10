"""Why did explicit cache creation return 404? Ask the API, then try it.

    python experiments/caching/checks/gemini_cache_probe.py

1. Lists every model whose name contains "flash" with its supported actions and version
   (free). Explicit caching needs "createCachedContent".
2. For gemini-3.8-flash and every 3.8-flash variant that lists createCachedContent, tries
   to create a 60-second cache holding this experiment's prefix, prints the result and
   deletes it straight away. Each attempt that succeeds costs about $0.004 (the ~5,400
   prefix tokens at the standard input rate) plus a few seconds of storage.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import arms  # noqa: E402
from google import genai  # noqa: E402

client = genai.Client(api_key=arms.GeminiCaching.api_key())

print("models with 'flash' in the name:")
cands = []
for m in client.models.list():
    if "flash" not in (m.name or ""):
        continue
    actions = list(m.supported_actions or [])
    print(f"  {m.name:<45} version={m.version}  actions={actions}")
    if "3.8-flash" in m.name and "createCachedContent" in actions:
        cands.append(m.name)

names = ["gemini-3.8-flash", "models/gemini-3.8-flash"] + [c for c in cands if c not in
                                                           ("models/gemini-3.8-flash",)]
text = arms.prefix("probe000")
print("\ncache creation attempts (60 s TTL, deleted immediately):")
for name in names:
    try:
        c = client.caches.create(model=name, config={
            "system_instruction": text, "display_name": "cachexp-probe", "ttl": "60s"})
        size = c.usage_metadata.total_token_count if c.usage_metadata else None
        print(f"  OK    {name:<40} -> {c.name} (model {c.model}, {size} tokens)")
        try:
            client.caches.delete(name=c.name)
        except Exception as e:
            print(f"        delete failed: {e!r} (expires in 60 s anyway)")
    except Exception as e:
        print(f"  FAIL  {name:<40} {str(e)[:300]}")
