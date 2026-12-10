"""Prompt layout, the arms, and caching-aware provider clients.

Every request has the same shape on every provider:

    system: "Reference code: <8 hex>\n\n" + SYSTEM_PROMPT + "\n\n" + guidelines.md   (~5k tokens)
    user:   "Ticket: <ticket text>"

The 8-hex reference code is the only thing that changes between arms:
  - control arms use a different code for every request, so no two requests share
    even their first tokens and no cache can match;
  - every other arm uses one code for all of its requests (and the sync sample has
    its own), so the whole system block is identical within the arm but differs
    between arms. Arms can therefore run at the same time without warming each
    other's caches, and a rerun (new nonce) cannot hit a cache left by an old one.
Token counts are the same in every arm, because only the hex digits differ.

Submission, polling and fetching are inherited from the root harness (providers.py);
only request building and the usage fields differ.
"""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))      # after this folder, so `run`/`report` stay ours

from providers import (AnthropicProvider, GeminiProvider, OpenAIProvider,  # noqa: E402
                       SYSTEM_PROMPT, iso, now, user_prompt)

GUIDELINES = (HERE / "data" / "guidelines.md").read_text()
WARMUP_TICKET = {"id": "warmup", "text": "Hello, which plan includes priority support?"}

# provider -> arm -> settings. `cache` is the provider-specific caching switch.
ARMS = {
    "anthropic": {
        "control":    dict(shared=False, cache=None, prewarm=False),
        "cache-5m":   dict(shared=True, cache="5m", prewarm=False),
        "cache-1h":   dict(shared=True, cache="1h", prewarm=False),
        "prewarm-1h": dict(shared=True, cache="1h", prewarm=True),
    },
    "openai": {
        "control": dict(shared=False, cache=None, prewarm=False),
        "cache":   dict(shared=True, cache="key", prewarm=False),
        "prewarm": dict(shared=True, cache="key", prewarm=True),
    },
    "gemini": {
        "control":  dict(shared=False, cache=None, prewarm=False),
        "implicit": dict(shared=True, cache="implicit", prewarm=False),
        "explicit": dict(shared=True, cache="explicit", prewarm=False),
    },
}
# The 20-request standard-price sample: sequential sync calls with the shared prefix.
SYNC_CACHE = {"anthropic": "5m", "openai": "key", "gemini": "implicit"}

# Documented minimum cacheable prefix (tokens). OpenAI: "varies by request settings" for
# models before GPT-5.6; no number is published for gpt-5.4-mini, so the gate there is
# that the sync sample actually reports cached tokens.
MIN_CACHEABLE = {"anthropic": 4096, "openai": None, "gemini": 4096}


def code(nonce: str, *parts: str) -> str:
    return hashlib.sha256("|".join((nonce, *parts)).encode()).hexdigest()[:8]


def prefix(ref: str) -> str:
    return f"Reference code: {ref}\n\n{SYSTEM_PROMPT}\n\n{GUIDELINES}"


def ref_for(nonce: str, provider: str, arm: str, ticket_id: str) -> str:
    if arm == "sync":
        return code(nonce, provider, "sync")
    if ARMS[provider][arm]["shared"]:
        return code(nonce, provider, arm)
    return code(nonce, provider, arm, ticket_id)


# --------------------------------------------------------------------------- usage
def split_usage(provider: str, raw: dict) -> dict:
    """Provider usage -> one schema. `input_uncached` is input billed at the normal rate;
    `input_total` is everything sent. Reads the provider's own fields only."""
    if provider == "anthropic":
        msg = raw["result"]["message"] if "result" in raw else raw
        u = msg.get("usage") or {}
        cc = u.get("cache_creation") or {}
        w5, w1 = cc.get("ephemeral_5m_input_tokens") or 0, cc.get("ephemeral_1h_input_tokens") or 0
        write = u.get("cache_creation_input_tokens") or 0
        if write and not (w5 or w1):          # no TTL breakdown: treat as 5m (the default)
            w5 = write
        read, unc = u.get("cache_read_input_tokens") or 0, u.get("input_tokens") or 0
        return dict(input_uncached=unc, cache_read=read, cache_write_5m=w5, cache_write_1h=w1,
                    cache_write=write, input_total=unc + read + write,
                    output=u.get("output_tokens") or 0)
    if provider == "openai":
        u = raw.get("usage") or {}
        d = u.get("prompt_tokens_details") or {}
        total, read, write = u.get("prompt_tokens") or 0, d.get("cached_tokens") or 0, \
            d.get("cache_write_tokens") or 0
        return dict(input_uncached=total - read - write, cache_read=read, cache_write_5m=0,
                    cache_write_1h=0, cache_write=write, input_total=total,
                    output=u.get("completion_tokens") or 0)
    u = raw.get("usage_metadata") or raw.get("usageMetadata") or {}
    g = lambda s, c: u.get(s) or u.get(c) or 0
    total = g("prompt_token_count", "promptTokenCount")
    read = g("cached_content_token_count", "cachedContentTokenCount")
    out = g("candidates_token_count", "candidatesTokenCount") + g("thoughts_token_count",
                                                                  "thoughtsTokenCount")
    return dict(input_uncached=total - read, cache_read=read, cache_write_5m=0, cache_write_1h=0,
                cache_write=0, input_total=total, output=out)


# --------------------------------------------------------------------------- Anthropic
class AnthropicCaching(AnthropicProvider):
    def __init__(self, model, nonce: str, arm: str):
        super().__init__(model)
        self.nonce, self.arm = nonce, arm
        self.ttl = SYNC_CACHE["anthropic"] if arm == "sync" else ARMS["anthropic"][arm]["cache"]

    def _params(self, ticket) -> dict:
        block = {"type": "text", "text": prefix(ref_for(self.nonce, "anthropic", self.arm, ticket["id"]))}
        if self.ttl:
            block["cache_control"] = {"type": "ephemeral", "ttl": self.ttl}
        return {
            "model": self.model,
            "max_tokens": self.max_output_tokens,
            "system": [block],
            "messages": [{"role": "user", "content": user_prompt(ticket["text"])}],
        }


# --------------------------------------------------------------------------- OpenAI
class OpenAICaching(OpenAIProvider):
    def __init__(self, model, nonce: str, arm: str):
        super().__init__(model)
        self.nonce, self.arm = nonce, arm
        self.use_key = (arm == "sync") or ARMS["openai"][arm]["cache"] == "key"

    def cache_key(self) -> str:
        return f"cachexp-{self.arm}-{code(self.nonce, 'openai', self.arm)}"

    def _body(self, ticket) -> dict:
        b = {
            "model": self.model,
            "max_completion_tokens": self.max_output_tokens,
            "reasoning_effort": "none",
            "messages": [
                {"role": "system", "content": prefix(ref_for(self.nonce, "openai", self.arm, ticket["id"]))},
                {"role": "user", "content": user_prompt(ticket["text"])},
            ],
        }
        if self.use_key:
            b["prompt_cache_key"] = self.cache_key()
        return b


# --------------------------------------------------------------------------- Gemini
class GeminiCaching(GeminiProvider):
    def __init__(self, model, nonce: str, arm: str, cache_name: str | None = None):
        super().__init__(model)
        self.nonce, self.arm, self.cache_name = nonce, arm, cache_name
        self.explicit = arm != "sync" and ARMS["gemini"][arm]["cache"] == "explicit"

    def _item_config(self, ticket) -> dict:
        cfg = {"max_output_tokens": self.max_output_tokens,
               "thinking_config": {"thinking_level": "LOW"}}
        if self.explicit:          # the prefix lives in the cache; it must not be sent again
            cfg["cached_content"] = self.cache_name
        else:
            cfg["system_instruction"] = prefix(ref_for(self.nonce, "gemini", self.arm, ticket["id"]))
        return cfg

    def create_cache(self, ttl_s: int) -> dict:
        c = self.client.caches.create(model=self.model, config={
            "system_instruction": prefix(code(self.nonce, "gemini", self.arm)),
            "display_name": f"cachexp-{self.arm}", "ttl": f"{ttl_s}s"})
        self.cache_name = c.name
        return {"name": c.name, "created_at": now(), "expire_time": iso(c.expire_time),
                "raw": c.model_dump(mode="json", exclude_none=True)}

    def delete_cache(self, name: str) -> None:
        self.client.caches.delete(name=name)

    def sync(self, ticket):
        def call():
            resp = self.client.models.generate_content(
                model=self.model, contents=user_prompt(ticket["text"]),
                config=self._item_config(ticket))
            return self._fields(resp.model_dump(mode="json", exclude_none=True))
        return self._timed_sync(ticket, call)

    def file_line(self, ticket) -> dict:
        """One line of the batch input file (REST GenerateContentRequest JSON).
        A file rather than inline requests: 1,000 x ~23 KB of prefix is over the
        inline-request size limit."""
        req = {
            "contents": [{"role": "user", "parts": [{"text": user_prompt(ticket["text"])}]}],
            "generationConfig": {"maxOutputTokens": self.max_output_tokens,
                                 "thinkingConfig": {"thinkingLevel": "LOW"}},
        }
        if self.explicit:
            req["cachedContent"] = self.cache_name
        else:
            req["systemInstruction"] = {"parts": [{"text": prefix(
                ref_for(self.nonce, "gemini", self.arm, ticket["id"]))}]}
        return {"key": ticket["id"], "request": req}

    def submit(self, tickets):
        import json
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            f.write("".join(json.dumps(self.file_line(t)) + "\n" for t in tickets))
            path = f.name
        try:
            up = self.client.files.upload(file=path, config={
                "display_name": f"cachexp-{self.arm}", "mime_type": "jsonl"})
        finally:
            Path(path).unlink(missing_ok=True)
        job = self.client.batches.create(model=self.model, src=up.name,
                                         config={"display_name": f"cachexp-{self.arm}"})
        return {"batch_id": job.name, "submitted_at": iso(job.create_time) or now(),
                "input_file": up.name}


CLASSES = {"anthropic": AnthropicCaching, "openai": OpenAICaching, "gemini": GeminiCaching}


def make(provider: str, model: str, nonce: str, arm: str, **kw):
    return CLASSES[provider](model, nonce, arm, **kw)
