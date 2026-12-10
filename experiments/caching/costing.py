"""Cost of a request from its usage split (arms.split_usage) and prices.yaml.

Every figure here is computed from provider-reported usage times list prices: it is
not a billed amount. summary.md labels them that way.

Schemes (keyword `scheme`):
  "promo"      Gemini rates through 2026-12-31 (the only rates for the other two providers)
  "2027"       Gemini rates from 2027-01-01 (same as promo for Anthropic and OpenAI)
Gemini batch cache reads have two readings (keyword `gemini_read`):
  "table"      the Batch tab's own context-caching row (half the standard rate)
  "standard"   "the standard context caching rates", as the batch-api page words it
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_prices() -> dict:
    return yaml.safe_load((ROOT / "prices.yaml").read_text())


def rates(prices: dict, provider: str, tier: str, scheme: str = "promo",
          gemini_read: str = "table") -> dict:
    """Flat dict of $/MTok for one provider and tier ("standard" | "batch")."""
    if provider == "gemini" and scheme == "2027":
        base, cache = prices["gemini-2027"], prices["gemini-2027"]["cache"]
    else:
        base, cache = prices[provider], prices["cache"][provider]
    r = {"input": base[tier]["input"], "output": base[tier]["output"], **cache[tier]}
    if provider == "gemini" and tier == "batch" and gemini_read == "standard":
        r["read"] = cache["batch_alt"]["read"]
    return r


def cost(provider: str, s: dict, r: dict) -> float:
    """s = arms.split_usage(...). OpenAI lists no cache-write price for gpt-5.4-mini,
    so any cache_write tokens it reports are charged at the input rate (and flagged)."""
    if provider == "anthropic":
        usd = (s["input_uncached"] * r["input"] + s["cache_write_5m"] * r["write_5m"]
               + s["cache_write_1h"] * r["write_1h"] + s["cache_read"] * r["read"])
    else:
        usd = ((s["input_uncached"] + s["cache_write"]) * r["input"] + s["cache_read"] * r["read"])
    return (usd + s["output"] * r["output"]) / 1_000_000


def uncached_cost(s: dict, r: dict) -> float:
    """The same tokens with no caching at all."""
    return (s["input_total"] * r["input"] + s["output"] * r["output"]) / 1_000_000


if __name__ == "__main__":
    p = load_prices()
    for prov in ("anthropic", "openai", "gemini"):
        for tier in ("standard", "batch"):
            print(prov, tier, rates(p, prov, tier), file=sys.stdout)
    print("gemini 2027 batch", rates(p, "gemini", "batch", "2027"))
    print("gemini batch, standard-rate reading", rates(p, "gemini", "batch", gemini_read="standard"))
