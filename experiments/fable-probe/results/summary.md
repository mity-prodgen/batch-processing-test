# Fable 5.2 vs Opus 5.5 token-use probe

6 configs × 20 prompts = 120 requests through the Message Batches API. Models `claude-fable-5-2` and `claude-opus-5-5`, `output_config.effort` low / medium / high, no `thinking` parameter (thinking can't be turned off on either model), `max_tokens` 32,000. Costs use the batch prices in `prices.yaml` (Fable $4 / $20, Opus $2 / $10 per million input / output tokens). Thinking tokens are `usage.output_tokens_details.thinking_tokens`; they are billed as output and included in the output counts.

**Total batch cost: $0.28.**

No failed, refused or truncated requests; every response reported its thinking-token count.

## Thinking tokens per request

| Config | Effort | Median | p90 | Max | Mean | Total | Mean output tokens |
|---|---|---:|---:|---:|---:|---:|---:|
| fable-low | low | 0 | 200 | 855 | 70 | 1,407 | 122 |
| fable-medium | medium | 0 | 200 | 849 | 68 | 1,363 | 117 |
| fable-high | high (default) | 22 | 212 | 1,336 | 132 | 2,631 | 148 |
| opus-low | low | 0 | 56 | 755 | 60 | 1,200 | 167 |
| opus-medium | medium (default) | 38 | 198 | 352 | 73 | 1,468 | 88 |
| opus-high | high | 44 | 240 | 596 | 109 | 2,184 | 172 |

Per task set (median / p90 / max). Each cell is 5 requests, so p90 equals the max.

| Config | tickets | one-step traps | multi-step traps | compute |
|---|---:|---:|---:|---:|
| fable-low | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 200 / 855 / 855 |
| fable-medium | 0 / 29 / 29 | 0 / 0 / 0 | 0 / 0 / 0 | 200 / 849 / 849 |
| fable-high | 17 / 25 / 25 | 0 / 75 / 75 | 70 / 75 / 75 | 212 / 1,336 / 1,336 |
| opus-low | 0 / 0 / 0 | 0 / 38 / 38 | 0 / 56 / 56 | 0 / 755 / 755 |
| opus-medium | 0 / 18 / 18 | 29 / 51 / 51 | 42 / 66 / 66 | 198 / 352 / 352 |
| opus-high | 12 / 18 / 18 | 32 / 62 / 62 | 60 / 145 / 145 | 240 / 596 / 596 |

## Fable ÷ Opus at each effort level

Ratios of totals over the same 20 prompts. Cost ratio uses each model's own price, so it is about 2× the token ratio.

The last column repeats the thinking ratio with the one prompt whose two counts differ most left out, to show how much a single prompt drives the total.

| Comparison | Thinking tokens | Output tokens | Mean thinking / request | Cost | Thinking, biggest-gap prompt left out |
|---|---:|---:|---:|---:|---|
| Fable low ÷ Opus low | 1.17× | 0.73× | 70 vs 60 | 1.52× | 1.01× (without `c-099`: 200 vs 0) |
| Fable medium ÷ Opus medium | 0.93× | 1.32× | 68 vs 73 | 2.51× | 0.43× (without `c-059`: 849 vs 267) |
| Fable high ÷ Opus high | 1.20× | 0.86× | 132 vs 109 | 1.75× | 0.78× (without `c-059`: 1,336 vs 515) |
| **Defaults: Fable high ÷ Opus medium** | 1.79× | 1.67× | 132 vs 73 | 3.06× | 1.08× (without `c-059`: 1,336 vs 267) |

Thinking-token ratio by task set:

| Comparison | tickets | one-step traps | multi-step traps | compute |
|---|---:|---:|---:|---:|
| Fable low ÷ Opus low | – | 0.00× | 0.00× | 1.32× |
| Fable medium ÷ Opus medium | 1.61× | 0.00× | 0.00× | 1.22× |
| Fable high ÷ Opus high | 1.69× | 0.43× | 0.67× | 1.38× |
| **Defaults: Fable high ÷ Opus medium** | 4.22× | 0.51× | 1.04× | 2.06× |

## Effect of each step down in effort

Change in total tokens over the 20 prompts (negative = fewer).

| Model | Step | Thinking tokens | Output tokens | Correct |
|---|---|---:|---:|---:|
| Fable 5.2 | high → medium | -48% | -21% | 20 → 20 |
| Fable 5.2 | medium → low | +3% | +4% | 20 → 20 |
| Fable 5.2 | high → low | -47% | -17% | 20 → 20 |
| Opus 5.5 | high → medium | -33% | -49% | 20 → 20 |
| Opus 5.5 | medium → low | -18% | +89% | 20 → 20 |
| Opus 5.5 | high → low | -45% | -3% | 20 → 20 |

## Accuracy and cost

Refused, failed and truncated requests count as wrong.

| Config | Correct | tickets | one-step traps | multi-step traps | compute | Input tokens | Output tokens | Batch cost | Cost per right answer |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fable-low | 20/20 | 5/5 | 5/5 | 5/5 | 5/5 | 2,274 | 2,434 | $0.0578 | $0.0029 |
| fable-medium | 20/20 | 5/5 | 5/5 | 5/5 | 5/5 | 2,274 | 2,336 | $0.0558 | $0.0028 |
| fable-high | 20/20 | 5/5 | 5/5 | 5/5 | 5/5 | 2,274 | 2,950 | $0.0681 | $0.0034 |
| opus-low | 20/20 | 5/5 | 5/5 | 5/5 | 5/5 | 2,274 | 3,340 | $0.0379 | $0.0019 |
| opus-medium | 20/20 | 5/5 | 5/5 | 5/5 | 5/5 | 2,274 | 1,769 | $0.0222 | $0.0011 |
| opus-high | 20/20 | 5/5 | 5/5 | 5/5 | 5/5 | 2,274 | 3,441 | $0.0390 | $0.0019 |
| **Total** | 120/120 | | | | | 13,644 | 16,270 | **$0.2808** | |

## Batches

| Config | Batch id | Ended as | Succeeded | Errored | Expired | Canceled | Turnaround |
|---|---|---|---:|---:|---:|---:|---|
| fable-low | `msgbatch_012VBj1P6gV6zTFLAq38i7ME` | ended | 20 | 0 | 0 | 0 | 1m 32s |
| fable-medium | `msgbatch_01Y7ekWi7x59x2YwvKqkcSnC` | ended | 20 | 0 | 0 | 0 | 1m 46s |
| fable-high | `msgbatch_019sHzjj8AjQMs67Wm5Bndz3` | ended | 20 | 0 | 0 | 0 | 1m 46s |
| opus-low | `msgbatch_016Sx3L7PZ2fRa7xur7BPvqA` | ended | 20 | 0 | 0 | 0 | 1m 30s |
| opus-medium | `msgbatch_01Co1i5QKgUs2cqxfNY2mMzb` | ended | 20 | 0 | 0 | 0 | 1m 35s |
| opus-high | `msgbatch_011Qk6iSVruDWpvfP1u9jW21` | ended | 20 | 0 | 0 | 0 | 1m 56s |

Turnaround is the API's `created_at` to `ended_at`.

## The 20 prompts

Same items for every config, recorded in `data/items.json` (seeded pick, 5 per task set, each from a different family or ticket label).

| Task set | Items |
|---|---|
| tickets | `t-0840` (account), `t-0966` (general), `t-0452` (shipping), `t-0896` (technical), `t-0709` (billing) |
| one-step traps | `h-120` (snail_well), `h-143` (potato_drying), `h-064` (successive_percent), `h-090` (average_speed), `h-164` (age_gap) |
| multi-step traps | `x-064` (river_current), `x-007` (base_rate), `x-045` (three_sets), `x-086` (handshakes), `x-056` (clock_angle) |
| compute | `c-042` (last_digits), `c-099` (recurrence_term), `c-059` (collatz_steps), `c-065` (grid_paths), `c-035` (days_between) |

## Totals check

`checks/verify_totals.py`, recomputed from the raw API responses in `results/raw/*_batch.jsonl`:

```
fable-low     in   2,274  out    2,434  thinking    1,407  $0.0578  OK
fable-medium  in   2,274  out    2,336  thinking    1,363  $0.0558  OK
fable-high    in   2,274  out    2,950  thinking    2,631  $0.0681  OK
opus-low      in   2,274  out    3,340  thinking    1,200  $0.0379  OK
opus-medium   in   2,274  out    1,769  thinking    1,468  $0.0222  OK
opus-high     in   2,274  out    3,441  thinking    2,184  $0.0390  OK
all           120 rows, total $0.2808 vs report $0.2808: OK
RESULT: PASS
```

## Limits

- 20 short single-turn prompts per config: enough to see a large gap between the models, not a small one, and nothing about long agent or coding sessions.
- One run per config; no repeats, so run-to-run variation isn't measured.
