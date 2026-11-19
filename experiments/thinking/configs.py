"""The 7 thinking configs, as thin subclasses of the original harness providers.

The base classes in providers.py build requests from a ticket and a fixed system
prompt. Here every request item carries its own `system` and `user` text (so the same
classes serve both tasks) and each config sets its own thinking parameters and
output cap. Submission, polling and result fetching are inherited unchanged.

An item is {"id", "system", "user"}; see tasks.py.
"""
from providers import AnthropicProvider, GeminiProvider, OpenAIProvider, iso, now


# --------------------------------------------------------------------------- Anthropic
class AnthropicThinking(AnthropicProvider):
    """claude-haiku-4-5. Haiku 4.5 only supports manual extended thinking:
    thinking={"type": "enabled", "budget_tokens": N}, N >= 1024 and < max_tokens
    (adaptive thinking returns 400 on it). Thinking tokens are reported in
    usage.output_tokens_details.thinking_tokens and are included in output_tokens."""

    def __init__(self, model, budget: int | None, max_tokens: int):
        super().__init__(model)
        self.budget = budget
        self.max_output_tokens = max_tokens

    def _params(self, item) -> dict:
        p = {
            "model": self.model,
            "max_tokens": self.max_output_tokens,
            "system": item["system"],
            "messages": [{"role": "user", "content": item["user"]}],
        }
        if self.budget:
            p["thinking"] = {"type": "enabled", "budget_tokens": self.budget}
        return p

    @staticmethod
    def _fields(msg) -> dict:
        raw = msg.model_dump(mode="json")
        details = (raw.get("usage") or {}).get("output_tokens_details") or {}
        return {
            "text": "".join(b.text for b in msg.content if b.type == "text"),
            "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens,
            "reasoning_tokens": details.get("thinking_tokens") or 0,
            "raw": raw,
        }


# --------------------------------------------------------------------------- OpenAI
class OpenAIReasoning(OpenAIProvider):
    """gpt-5.4-mini via Chat Completions. reasoning_effort accepts none | low | medium |
    high | xhigh on this model (default none). Reasoning tokens are reported in
    usage.completion_tokens_details.reasoning_tokens and included in completion_tokens."""

    def __init__(self, model, effort: str, max_tokens: int):
        super().__init__(model)
        self.effort = effort
        self.max_output_tokens = max_tokens

    def _body(self, item) -> dict:
        return {
            "model": self.model,
            "max_completion_tokens": self.max_output_tokens,
            "reasoning_effort": self.effort,
            "messages": [
                {"role": "system", "content": item["system"]},
                {"role": "user", "content": item["user"]},
            ],
        }


# --------------------------------------------------------------------------- Gemini
class GeminiThinking(GeminiProvider):
    """gemini-3.8-flash. thinking_config.thinking_level accepts LOW | MEDIUM | HIGH
    (MINIMAL is rejected; default MEDIUM). Thinking tokens are reported in
    usage_metadata.thoughts_token_count, separate from candidates_token_count; both are
    billed as output and both count against max_output_tokens."""

    def __init__(self, model, level: str, max_tokens: int):
        super().__init__(model)
        self.level = level
        self.max_output_tokens = max_tokens

    def _item_config(self, item) -> dict:
        return {
            "system_instruction": item["system"],
            "max_output_tokens": self.max_output_tokens,
            "thinking_config": {"thinking_level": self.level},
        }

    def sync(self, item):
        def call():
            resp = self.client.models.generate_content(
                model=self.model, contents=item["user"], config=self._item_config(item))
            return self._fields(resp.model_dump(mode="json", exclude_none=True))
        return self._timed_sync(item, call)

    def submit(self, items):
        src = [{
            "contents": [{"role": "user", "parts": [{"text": it["user"]}]}],
            "metadata": {"key": it["id"]},
            "config": self._item_config(it),
        } for it in items]
        job = self.client.batches.create(model=self.model, src=src,
                                         config={"display_name": "thinking-experiment"})
        return {"batch_id": job.name, "submitted_at": iso(job.create_time) or now()}


# --------------------------------------------------------------------------- the 7 configs
# Output caps are set well above anything the sync samples need so high-effort runs
# aren't cut off; you pay only for tokens actually generated. Truncation is still
# detected per request (stop_reason / finish_reason) and reported.
CONFIGS = {
    "gemini-low":    dict(provider="gemini", setting="LOW",    level=1, cls=GeminiThinking, kw=dict(level="LOW", max_tokens=65536)),
    "gemini-medium": dict(provider="gemini", setting="MEDIUM", level=2, cls=GeminiThinking, kw=dict(level="MEDIUM", max_tokens=65536)),
    "gemini-high":   dict(provider="gemini", setting="HIGH",   level=3, cls=GeminiThinking, kw=dict(level="HIGH", max_tokens=65536)),
    "haiku-off":     dict(provider="anthropic", setting="thinking off", level=1, cls=AnthropicThinking, kw=dict(budget=None, max_tokens=8192)),
    "haiku-think4k": dict(provider="anthropic", setting="budget 4,000", level=3, cls=AnthropicThinking, kw=dict(budget=4000, max_tokens=12000)),
    "gpt-low":       dict(provider="openai", setting="effort low",  level=1, cls=OpenAIReasoning, kw=dict(effort="low", max_tokens=32000)),
    "gpt-high":      dict(provider="openai", setting="effort high", level=3, cls=OpenAIReasoning, kw=dict(effort="high", max_tokens=32000)),
}

# (low, high) pair per model for flips and marginal cost.
PAIRS = {
    "gemini": ("gemini-low", "gemini-high"),
    "anthropic": ("haiku-off", "haiku-think4k"),
    "openai": ("gpt-low", "gpt-high"),
}

PROVIDER_CLASSES = {"anthropic": AnthropicProvider, "openai": OpenAIProvider,
                    "gemini": GeminiProvider}


def make(config: str, model: str):
    c = CONFIGS[config]
    return c["cls"](model, **c["kw"])
