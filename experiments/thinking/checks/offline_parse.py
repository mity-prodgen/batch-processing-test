"""Offline: push fake OpenAI / Gemini batch results (with reasoning) through fetch -> enrich,
checking grading, truncation flags and the thinking/answer token split. Uses dummy
API keys; nothing leaves the machine.

    python experiments/thinking/checks/offline_parse.py
"""
import json, os, sys, types, shutil
from pathlib import Path
from pathlib import Path
ROOT = str(Path(__file__).resolve().parents[3])
sys.path[:0] = [ROOT, ROOT + "/experiments/thinking"]
for k in ("OPENAI_API_KEY", "GEMINI_API_KEY"):
    os.environ[k] = "dummy-offline"
import analyze
from configs import make
import importlib.util as _u; _s = _u.spec_from_file_location("trun", ROOT + "/experiments/thinking/run.py"); _m = _u.module_from_spec(_s); _s.loader.exec_module(_m); enrich = _m.enrich
from tasks import load
NS = types.SimpleNamespace
items = load("hard")[:4]  # 4 items: correct, trap, truncated, failed
ans = [items[0]["key"], items[1]["intuitive"], None, None]

# --- OpenAI: output file + error file, as the Batch API returns them
def oa_body(text, fin, comp, reas):
    return {"id": "x", "choices": [{"index": 0, "finish_reason": fin, "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 60, "completion_tokens": comp, "total_tokens": 60 + comp,
                      "completion_tokens_details": {"reasoning_tokens": reas}}}
out = [{"custom_id": items[0]["id"], "response": {"status_code": 200, "body": oa_body(f"ANSWER: {ans[0]}", "stop", 300, 290)}},
       {"custom_id": items[1]["id"], "response": {"status_code": 200, "body": oa_body(f"ANSWER: {ans[1]}", "stop", 50, 40)}},
       {"custom_id": items[2]["id"], "response": {"status_code": 200, "body": oa_body("", "length", 32000, 32000)}}]
err = [{"custom_id": items[3]["id"], "response": None, "error": {"code": "batch_expired", "message": "expired"}}]
p = make("gpt-high", "gpt-5.4-mini")
p.client.batches.retrieve = lambda bid: NS(output_file_id="o", error_file_id="e")
p.client.files.content = lambda fid: NS(text="\n".join(json.dumps(x) for x in (out if fid == "o" else err)))
oa = enrich(p.fetch("b", items), "gpt-high", "hard", items)

# --- Gemini: inline responses (thoughts separate from candidates)
from google.genai import types as gt
def gm(text, fin, cand, th):
    return gt.GenerateContentResponse(
        candidates=[gt.Candidate(content=gt.Content(role="model", parts=[gt.Part(text=text)] if text else []), finish_reason=fin)],
        usage_metadata=gt.GenerateContentResponseUsageMetadata(prompt_token_count=55, candidates_token_count=cand, thoughts_token_count=th))
inl = [gt.InlinedResponse(response=gm(f"ANSWER: {ans[0]}", "STOP", 6, 900), metadata={"key": items[0]["id"]}),
       gt.InlinedResponse(response=gm(f"**ANSWER:** {ans[1]}", "STOP", 8, 120), metadata={"key": items[1]["id"]}),
       gt.InlinedResponse(response=gm("", "MAX_TOKENS", 0, 32768), metadata={"key": items[2]["id"]}),
       gt.InlinedResponse(error=gt.JobError(code=13, message="internal"), metadata={"key": items[3]["id"]})]
g = make("gemini-high", "gemini-3.8-flash")
g.client.batches.get = lambda name: NS(dest=NS(inlined_responses=inl, file_name=None))
gr = enrich(g.fetch("b", items), "gemini-high", "hard", items)

for name, rows in (("gpt-high", oa), ("gemini-high", gr)):
    for r in rows:
        print(f"{name:11} {r['id']} {r['status']:9} parsed={r['parsed']} correct={r['correct']} trap={r['fell_for_trap']} "
              f"trunc={r['truncated']} think={r['thinking_tokens']} answer={r['answer_tokens']} out={r['output_tokens']} "
              f"raw_usage={analyze.raw_usage(r['provider'], r.get('raw'))}")
