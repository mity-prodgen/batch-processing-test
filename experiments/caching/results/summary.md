# Does prompt caching stack with the batch discount?

Generated 2026-12-10T06:26:18-08:00 from the raw per-request JSONL in `results/raw/`. Same 1,000 tickets as the first run, each preceded by a ~5,000-token labeling guide (`data/guidelines.md`).

**Every dollar figure in this file is computed from provider-reported usage times list prices.** The section "Billed amounts" compares it with what each provider billed.

## Findings

- **Anthropic (`claude-haiku-4-5`): yes, the cache rate shows up on top of batch in usage.** cache-5m: 999/1,000 requests hit, input cost -89% vs control, 94.6% below standard uncached; cache-1h: 999/1,000 requests hit, input cost -89% vs control, 94.5% below standard uncached; prewarm-1h: 999/1,000 requests hit, input cost -89% vs control, 94.3% below standard uncached.
- **OpenAI (`gpt-5.4-mini`): yes, the cache rate shows up on top of batch in usage.** cache: 997/1,000 requests hit, input cost -85% vs control, 92.3% below standard uncached; prewarm: 997/1,000 requests hit, input cost -85% vs control, 92.2% below standard uncached.
- **Gemini (`gemini-3.8-flash`): only marginally: few batch requests hit the cache.** implicit: 133/1,000 requests hit, input cost -7% vs control, 53.5% below standard uncached.

All of the above is computed from usage. Checked against each provider's billing dashboard (details under "Billed amounts"):

- **Anthropic (`claude-haiku-4-5`):** Confirmed. Billed $3.81 vs $3.8142 computed; every token count matches. Without the batch discount on cache reads the day would be ~$4.66, without the cache discount ~$11.43.
- **OpenAI (`gpt-5.4-mini`):** Confirmed. Billed $1.66 vs $2.5716 computed; every request and token matches. The gap is 481 requests that ran in the free "Data sharing incentive tier". Without the cache discount the bill would be ~$5.00 even with that allowance.
- **Gemini (`gemini-3.8-flash`):** Confirmed. Billed $4.25 vs $4.2525 computed; every SKU matches the recorded tokens. Batch input and output were billed at batch rates ($3.93, $0.22), and the 455,105 batch cache-read tokens at the Batch-tab cache rate ($0.0375/M: $0.02, where the standard cache rate would give $0.03). So Gemini billed the cache discount on top of batch, at the rate its pricing page lists; it just applied to few tokens (133 of 1,000 requests hit).

Observations from the run:

- **Gemini explicit caching could not be run.** `client.caches.create` for
  `gemini-3.8-flash` returned `404 Not Found` with an empty message every time: at 02:35 UTC
  during submission, in `checks/gemini_cache_probe.py` (both `gemini-3.8-flash` and
  `models/gemini-3.8-flash`), and on 2 later retries of `go` at 04:28, 04:29 UTC. `models.list` nonetheless reports
  `createCachedContent` for that model. The request was well formed (the SDK adds the `models/` prefix itself). So the
  docs' "Context caching is supported for batch requests" could not be tested on this
  model with this key; only implicit caching was measured for Gemini.
- **Pre-warming made no difference** for Anthropic or OpenAI. The Anthropic pre-warm request
  wrote the 1-hour cache (5,651 tokens) at 02:21:46 UTC; its batch was submitted at 02:23:53,
  and one request inside the batch still wrote the same prefix again, exactly as in the
  un-warmed arms. This suggests batch requests do not see a cache entry written by a
  synchronous request, but it is one run per arm.
- **5-minute and 1-hour caches gave the same result** because every batch finished in under
  4 minutes; a slower batch could separate them.
- **Gemini implicit hits were partial:** the median hit covered 3,421 of about 5,435 prefix
  tokens, the same partial match seen in the sync sample (2 of 20 hits).
- **OpenAI usage reports no cache writes** for `gpt-5.4-mini` (`cache_write_tokens` is null),
  and its pricing lists no write price, so writes cost nothing extra here as far as usage shows.
- **Gemini batch responses carry `serviceTier: SERVICE_TIER_STANDARD`** in their usage block.
  Only a label: Cloud Billing charged those requests at batch rates (see "Billed amounts").
- **Submission was sequential, not simultaneous:** each ~23 MB batch took 1-4 minutes to
  upload, so the nine batches went in over 18 minutes (02:16-02:35 UTC). Each arm has its own
  prefix, so this does not let one arm warm another's cache.
- **Accuracy** was 98.1-99.1% in every arm. In the first run, without the guide, it was
  94.8% (Anthropic), 98.1% (OpenAI) and 94.4% (Gemini), so the guide helped Anthropic and
  Gemini by about 3-4 points and OpenAI hardly at all.

## Headline: arm 1 (uncached) vs arm 2 (cached), both through batch

| Provider | Arm | Requests with cache reads | Prefix tokens from cache | Cost, computed from usage | vs control | Effective discount vs standard uncached |
|---|---|---|---|---|---|---|
| Anthropic (`claude-haiku-4-5`) | control | 0 / 1,000 (0.0%) | 0.0% | $2.8492 | — | 50.0% |
| Anthropic (`claude-haiku-4-5`) | cache-5m | 999 / 1,000 (99.9%) | 99.9% | $0.3102 | -89.1% | 94.6% |
| Anthropic (`claude-haiku-4-5`) | cache-1h | 999 / 1,000 (99.9%) | 99.9% | $0.3124 | -89.0% | 94.5% |
| Anthropic (`claude-haiku-4-5`) | prewarm-1h | 999 / 1,000 (99.9%) | 99.9% | $0.3237 | -88.6% | 94.3% |
| OpenAI (`gpt-5.4-mini`) | control | 0 / 1,000 (0.0%) | 0.0% | $1.9536 | — | 50.0% |
| OpenAI (`gpt-5.4-mini`) | cache | 997 / 1,000 (99.7%) | 94.9% | $0.2994 | -84.7% | 92.3% |
| OpenAI (`gpt-5.4-mini`) | prewarm | 997 / 1,000 (99.7%) | 94.9% | $0.3045 | -84.4% | 92.2% |
| Gemini (`gemini-3.8-flash`) | control | 0 / 1,000 (0.0%) | 0.0% | $2.1505 | — | 50.0% |
| Gemini (`gemini-3.8-flash`) | implicit | 133 / 1,000 (13.3%) | 8.4% | $2.0198 | -6.1% | 53.5% |

Gemini is at promotional rates with cache reads at the Batch-tab rate here; the other readings are in the Gemini table below. Pre-warm requests and the explicit cache's creation and storage are included in their arm's cost.

## Tokens per arm (sums over successful requests, from provider usage)

| Provider | Arm | OK / total | Uncached input | Cache read | Cache write 5m | Cache write 1h | Cache write (OpenAI) | Total input | Output | Label accuracy |
|---|---|---|---|---|---|---|---|---|---|---|
| anthropic | control | 1,000 / 1,000 | 5,678,497 | 0 | 0 | 0 | 0 | 5,678,497 | 4,000 | 98.1% |
| anthropic | cache-5m | 1,000 / 1,000 | 28,906 | 5,643,351 | 5,649 | 0 | 5,649 | 5,677,906 | 4,000 | 98.1% |
| anthropic | cache-1h | 1,000 / 1,000 | 28,906 | 5,645,349 | 0 | 5,651 | 5,651 | 5,679,906 | 4,000 | 98.1% |
| anthropic | prewarm-1h | 1,000 / 1,000 | 28,906 | 5,645,349 | 0 | 5,651 | 5,651 | 5,679,906 | 4,000 | 98.1% |
| openai | control | 1,000 / 1,000 | 5,185,601 | 0 | 0 | 0 | 0 | 5,185,601 | 4,006 | 98.7% |
| openai | cache | 1,000 / 1,000 | 284,274 | 4,901,888 | 0 | 0 | 0 | 5,186,162 | 4,000 | 99.1% |
| openai | prewarm | 1,000 / 1,000 | 287,602 | 4,898,560 | 0 | 0 | 0 | 5,186,162 | 4,006 | 98.9% |
| gemini | control | 1,000 / 1,000 | 5,464,817 | 0 | 0 | 0 | 0 | 5,464,817 | 53,980 | 98.1% |
| gemini | implicit | 1,000 / 1,000 | 5,010,875 | 455,105 | 0 | 0 | 0 | 5,465,980 | 65,975 | 98.1% |

Prefix size used for "prefix tokens from cache":

- anthropic: 5,651 tokens (exact: cache read + write); documented minimum 4096
- openai: 5,163 tokens (approx: control input minus the first run's input for the same ticket); documented minimum not published for this model
- gemini: 5,448 tokens (approx: control input minus the first run's input for the same ticket); documented minimum 4096
- OpenAI reports `cached_tokens` rounded down to a multiple of 128 and only up to the last internal breakpoint, so its share stays below 100% even when every request hits.

## Cost per arm, computed from usage

| Provider | Arm | Batch, with cache rates | Side costs | Same tokens at batch, no cache | Same tokens at standard, no cache |
|---|---|---|---|---|---|
| anthropic | control | $2.8492 | — | $2.8492 | $5.6985 |
| anthropic | cache-5m | $0.3102 | — | $2.8490 | $5.6979 |
| anthropic | cache-1h | $0.3124 | — | $2.8500 | $5.6999 |
| anthropic | prewarm-1h | $0.3124 | $0.0113 (pre-warm request at standard price) | $2.8500 | $5.6999 |
| openai | control | $1.9536 | — | $1.9536 | $3.9072 |
| openai | cache | $0.2994 | — | $1.9538 | $3.9076 |
| openai | prewarm | $0.3006 | $0.0039 (pre-warm request at standard price) | $1.9538 | $3.9076 |
| gemini | control | $2.1505 | — | $2.1505 | $4.3010 |
| gemini | implicit | $2.0198 | — | $2.1734 | $4.3469 |

### Gemini, four ways

The pricing page's Batch tab lists a context-caching rate of half the standard one, while the batch-api page says batch cache hits pay "the standard context caching rates". The bill settled it: the batch cache reads were charged at the Batch-tab rate (first column). The promotional rates end on 2026-12-31.

| Arm | Promo, Batch-tab cache rate | Promo, standard cache rate | 2027, Batch-tab cache rate | 2027, standard cache rate |
|---|---|---|---|---|
| control | $2.1505 | $2.1505 | $4.3010 | $4.3010 |
| implicit | $2.0198 | $2.0369 | $4.0397 | $4.0738 |

## Does the cache discount show up on top of batch?

Arm 2 vs arm 1 for each provider: same tickets, same token count, both batch. "Cache saving" is what the cached arm saved on input relative to the control, as a share of the control's input cost. If caching did nothing under batch this is about 0%; if every prefix token were read at the cache rate it would approach the cache discount on the prefix share of input.

- **anthropic cache-5m**: input cost $0.3002 vs control $2.8392 (89.4% cache saving); 999 of 1,000 requests read from cache, 5,643,351 cached tokens, 5,649 written. Control cache reads: 0 (should be 0).
- **anthropic cache-1h**: input cost $0.3024 vs control $2.8392 (89.4% cache saving); 999 of 1,000 requests read from cache, 5,645,349 cached tokens, 5,651 written. Control cache reads: 0 (should be 0).
- **anthropic prewarm-1h**: input cost $0.3137 vs control $2.8392 (89.0% cache saving); 999 of 1,000 requests read from cache, 5,645,349 cached tokens, 5,651 written. Control cache reads: 0 (should be 0).
- **openai cache**: input cost $0.2904 vs control $1.9446 (85.1% cache saving); 997 of 1,000 requests read from cache, 4,901,888 cached tokens. Control cache reads: 0 (should be 0).
- **openai prewarm**: input cost $0.2954 vs control $1.9446 (84.8% cache saving); 997 of 1,000 requests read from cache, 4,898,560 cached tokens. Control cache reads: 0 (should be 0).
- **gemini implicit**: input cost $1.8961 vs control $2.0493 (7.5% cache saving); 133 of 1,000 requests read from cache, 455,105 cached tokens. Control cache reads: 0 (should be 0).

Usage-reported cached tokens show the provider *recognised* a cache hit under batch. Whether the bill applied the cache rate on top of the batch rate can only be confirmed against the billed amounts below.

## Sync sample: standard-price caching baseline (20 requests per provider)

Sent one after another, same prefix (own reference code), cache on (Anthropic 5m, OpenAI `prompt_cache_key`, Gemini implicit).

| Provider | OK | Requests with cache reads | Cached tokens | Cost with cache | Same tokens, no cache | Saving | Median latency |
|---|---|---|---|---|---|---|---|
| anthropic | 20 / 20 | 19 | 107,350 | $0.0188 | $0.1140 | 83.5% | 2.30s |
| openai | 20 / 20 | 19 | 94,848 | $0.0141 | $0.0781 | 81.9% | 2.89s |
| gemini | 20 / 20 | 2 | 6,850 | $0.0821 | $0.0868 | 5.3% | 5.63s |

## Batch ids and times (for matching dashboard line items)

All times UTC, as reported by the provider where it gives them.

| Provider / arm | Batch id | Submitted | Ended | Turnaround | Final status | Pre-warm at |
|---|---|---|---|---|---|---|
| anthropic/control | `msgbatch_011swy733Hk5iRHu3e3mvdCb` | 2026-12-10T02:16:44+00:00 | 2026-12-10T02:20:23+00:00 | 3m 39s | ended | — |
| anthropic/cache-5m | `msgbatch_01V4LNioAW3C5NoKgsKeyPf6` | 2026-12-10T02:19:53+00:00 | 2026-12-10T02:22:29+00:00 | 2m 36s | ended | — |
| anthropic/cache-1h | `msgbatch_01R3jTtZW2KXZL1busFqMK1u` | 2026-12-10T02:21:44+00:00 | 2026-12-10T02:24:27+00:00 | 2m 43s | ended | — |
| anthropic/prewarm-1h | `msgbatch_01C18KFsra7eKYQse13vQRM4` | 2026-12-10T02:23:53+00:00 | 2026-12-10T02:26:40+00:00 | 2m 47s | ended | 2026-12-10T02:21:46+00:00 |
| openai/control | `batch_6b1a0d6e9b048190a92ea80ae0ee4900` | 2026-12-10T02:24:46+00:00 | 2026-12-10T02:26:47+00:00 | 2m 01s | completed | — |
| openai/cache | `batch_6b1a0e6860688190b718b556dcfe7fe2` | 2026-12-10T02:28:56+00:00 | 2026-12-10T02:31:13+00:00 | 2m 17s | completed | — |
| openai/prewarm | `batch_6b1a0eb8e08c81908f599ebf4d674007` | 2026-12-10T02:30:16+00:00 | 2026-12-10T02:32:31+00:00 | 2m 15s | completed | 2026-12-10T02:28:59+00:00 |
| gemini/control | `batches/ojhu9gu8ojxsh51kigd98mb74c2bxoitcc8l` | 2026-12-10T02:31:26+00:00 | 2026-12-10T02:35:09+00:00 | 3m 43s | JOB_STATE_SUCCEEDED | — |
| gemini/implicit | `batches/gsm0f6upzwuwnrchwehvreh6h1cxbwhn74kn` | 2026-12-10T02:35:10+00:00 | 2026-12-10T02:38:13+00:00 | 3m 03s | JOB_STATE_SUCCEEDED | — |
| anthropic / sync sample | (20 sync requests) | 2026-12-10T02:06:54+00:00 | 2026-12-10T02:08:48+00:00 | 1m 54s | — | — |
| openai / sync sample | (20 sync requests) | 2026-12-10T02:06:53+00:00 | 2026-12-10T02:09:08+00:00 | 2m 15s | — | — |
| gemini / sync sample | (20 sync requests) | 2026-12-10T02:06:53+00:00 | 2026-12-10T02:10:19+00:00 | 3m 26s | — | — |

Run nonce `efeb8127` (salts the reference codes so arms and reruns never share a cache).

## Billed amounts (from each provider's dashboard)

Dashboard figures are typed into `results/billing.yaml` by hand; this section compares them with the usage recorded in `results/raw/`.

| Provider | Dashboard source | Billed amount | Computed from usage (all arms + sync + pre-warm) | Difference |
|---|---|---|---|---|
| Anthropic (`claude-haiku-4-5`) | Anthropic Console: Usage > Token usage (hourly, UTC) and the cost page, read 2026-12-10 | $3.8100 | $3.8142 | -$0.0042 |
| OpenAI (`gpt-5.4-mini`) | OpenAI platform: cost page (Dec 10) and Usage > Batch tab, read 2026-12-10 | $1.6600 | $2.5716 | -$0.9116 |
| Gemini (`gemini-3.8-flash`) | Google Cloud Billing > Reports by SKU (Gemini API), read 2026-12-10; also AI Studio usage | $4.2500 | $4.2525 | -$0.0025 |

### Anthropic (`claude-haiku-4-5`): dashboard tokens vs recorded usage

Window: 2026-12-10 02:00-03:00 UTC.

| Token type | Dashboard | Recorded | Match |
|---|---|---|---|
| Uncached input | 5,765,790 | 5,765,790 | yes |
| Cache read | 17,041,399 | 17,041,399 | yes |
| Cache write 5m | 11,299 | 11,299 | yes |
| Cache write 1h | 16,953 | 16,953 | yes |
| Output | 16,084 | 16,084 | yes |
| All types, batch | 22,732,215 | 22,732,215 | yes |
| All types, standard | 119,310 | 119,310 | yes |

The Console shows $3.81 for Dec 10, the computed $3.8142 rounded to the cent. Had the 16.93M batch cache-read tokens been billed at the standard cache rate ($0.10/M) instead of the batch-discounted one ($0.05/M), the day would show about $4.66; billed as plain batch input ($0.50/M), about $11.43. So Anthropic billed the cache discount on top of the batch discount.

### OpenAI (`gpt-5.4-mini`): dashboard tokens vs recorded usage

Window: 2026-12-10 (day as shown on the dashboard).

| Token type | Dashboard | Recorded | Match |
|---|---|---|---|
| Requests, batch | 3,000 | 3,000 | yes |
| Input (cached + uncached), batch | 15,557,925 | 15,557,925 | yes |
| Output, batch | 12,012 | 12,012 | yes |
| Requests, standard | 21 | 21 | yes |
| Input (cached + uncached), standard | 108,871 | 108,871 | yes |
| Output, standard | 84 | 84 | yes |

The dashboard shows $1.66 against $2.5716 computed at list prices. The usage page's Batch tab matches every request and token (table above). Its Processing tiers tab explains the gap: 481 of the 3,021 requests (2,494,111 input + 1,924 output tokens) ran in the "Data sharing incentive tier", the rest (2,540 requests, 13,172,685 input, 10,172 output) in "default"; the two add up exactly to the recorded totals. The incentive tier is very likely OpenAI's complimentary daily tokens for organizations that share data (its size, just under 2.5M tokens, matches that allowance's cap for mini models; the terms were not checked here). If those 481 requests were free and all from the control batch (submitted first, at 02:24 UTC), the bill would be $1.63; $1.66 corresponds to about 464 control and 17 cached-arm requests being free. Without a cache discount the bill would be about $5.00 even with that allowance, so OpenAI did bill the cached-input rate on top of batch. The exact rate on the cached tokens is not visible: no dashboard view seen splits cached from uncached input.

### Gemini (`gemini-3.8-flash`): dashboard tokens vs recorded usage

Window: Dec 10 billing report.

| Token type | Dashboard | Recorded | Match |
|---|---|---|---|
| Uncached input, batch | 10,475,692 | 10,475,692 | yes |
| Cache read, batch | 455,105 | 455,105 | yes |
| Output, batch | 119,955 | 119,955 | yes |
| Uncached input, standard | 102,487 | 102,487 | yes |
| Cache read, standard | 6,850 | 6,850 | yes |
| Output, standard | 1,268 | 1,268 | yes |

Cloud Billing lists six gemini-3.8-flash SKUs. Batch: "input token count ... text batch" 10,475,692 ($3.93), "output token count ... text batch" 119,955 ($0.22), "input token count ... text batch caching" 455,105 ($0.02). Standard (the 20-request sync sample): input 102,487 ($0.08), cached input 6,850 ($0.00), output 1,268 ($0.00). Subtotal $4.25. The batch charges posted about a day after the sync sample's. At standard rates the batches would have cost $8.34, and at the standard cache rate the caching SKU would read $0.03, so the responses' serviceTier "STANDARD" label did not mean standard pricing. AI Studio's usage view ("1 Day") showed 17 requests and 9,153 input tokens more than the sync sample; that extra traffic was not billed. No context-cache storage SKU appears, as expected (no explicit cache was ever created).

Gemini's explicit-cache attempts all returned 404 (see Findings), so no cache was created and no cache storage should be billed.

## What the docs say (checked 2026-12-08)

Anthropic:
- Batch + cache: "Batch API and prompt caching discounts can be combined." ([pricing](https://platform.claude.com/docs/en/about-claude/pricing))
- Cache hits in batches: "cache hits are provided on a best-effort basis." Typical range quoted: "30 percent to 98 percent". ([batch processing](https://platform.claude.com/docs/en/build-with-claude/batch-processing))
- Duration: "consider using the 1-hour cache duration" for batches with shared context. (batch processing)
- Minimum: "4,096 tokens for ... Claude Haiku 4.5". Shorter prompts are processed without caching, "and no error is returned." ([prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching))
- No batch price is listed for cache writes or reads; the batch rates used here are the standard cache rates halved.

OpenAI:
- The Batch pricing table lists `gpt-5.4-mini` cached input at $0.0375 per 1M (standard $0.075). ([pricing](https://developers.openai.com/api/docs/pricing))
- Neither the batch guide nor the caching guide says in words that the two discounts combine. The batch guide says only "50% cost discount compared to synchronous APIs". ([batch](https://developers.openai.com/api/docs/guides/batch))
- Minimum: for models before GPT-5.6 it "varies with request settings"; no number is given for `gpt-5.4-mini`. ([prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching))
- `prompt_cache_key`: "Keys influence routing; they do not pin requests to a machine". Guidance is about 15 requests per minute per key. (prompt caching)

Gemini:
- "Context caching is supported for batch requests." A batch cache hit pays "the standard context caching rates". ([batch API](https://aistudio.google.com/docs/batch-api))
- The pricing page's Batch tab nonetheless lists context caching at $0.0375 per 1M "through December 31, 2026" ($0.075 from 2027). ([pricing](https://aistudio.google.com/docs/pricing))
- Implicit caching "offers no guaranteed retention window or cost savings." Minimum for `gemini-3.8-flash`: 4,096 tokens. ([caching](https://aistudio.google.com/docs/caching))
- Whether implicit caching applies to batch requests: not stated.
