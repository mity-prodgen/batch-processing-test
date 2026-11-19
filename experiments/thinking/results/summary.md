# Does more thinking buy accuracy?

Generated 2026-11-18T20:48:29-08:00 from the raw per-request results in `raw/`. Models: `gemini-3.8-flash`, `claude-haiku-4-5`, `gpt-5.4-mini`.

| Config | Task | Accuracy | Fell for trap | Visible working · accuracy when answer-only | Thinking tok / req (median / p90 / max) | Output tok: thinking / answer | Batch cost | Standard cost | $ per 1k correct (batch) | Batch turnaround | Truncated / failed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `gemini-low` | easy | 94.6% (946/1,000) | – | – | 36 / 76 / 527 | 38,782 / 978 | $0.0993 | $0.1986 | $0.1050 | 1m 55s | 0 / 0 |
| `gemini-medium` | easy | 94.3% (943/1,000) | – | – | 176 / 257 / 1,214 | 176,199 / 939 | $0.3569 | $0.7138 | $0.3784 | 21m 49s | 0 / 0 |
| `gemini-high` | easy | 94.7% (947/1,000) | – | – | 267 / 347 / 5,865 | 290,284 / 942 | $0.5708 | $1.1416 | $0.6027 | 2m 23s | 0 / 0 |
| `haiku-off` | easy | 94.8% (948/1,000) | – | – | 0 / 0 / 0 | 0 / 4,000 | $0.0460 | $0.0919 | $0.0485 | 3m 01s | 0 / 0 |
| `haiku-think4k` | easy | 93.8% (938/1,000) | – | – | 124 / 185 / 518 | 127,361 / 6,564 | $0.3858 | $0.7715 | $0.4113 | 2m 53s | 0 / 0 |
| `gpt-low` | easy | 96.8% (968/1,000) | – | – | 5 / 15 / 49 | 7,865 / 9,994 | $0.0669 | $0.1337 | $0.0691 | 3m 41s | 0 / 0 |
| `gpt-high` | easy | 96.1% (961/1,000) | – | – | 31 / 44 / 166 | 32,547 / 10,000 | $0.1224 | $0.2448 | $0.1274 | 4m 17s | 0 / 0 |
| `gemini-low` | hard | 100.0% (200/200) | 0.0% | 0% · 100.0% (200/200) | 90 / 176 / 323 | 20,452 / 1,064 | $0.0458 | $0.0917 | $0.2292 | 1m 18s | 0 / 0 |
| `gemini-medium` | hard | 100.0% (200/200) | 0.0% | 0% · 100.0% (200/200) | 123 / 243 / 356 | 28,225 / 1,069 | $0.0604 | $0.1208 | $0.3021 | 1m 39s | 0 / 0 |
| `gemini-high` | hard | 100.0% (200/200) | 0.0% | 0% · 100.0% (200/200) | 232 / 384 / 575 | 49,018 / 1,062 | $0.0994 | $0.1988 | $0.4970 | 1m 30s | 0 / 0 |
| `haiku-off` | hard | 92.5% (185/200) | 0.0% | 68% · 77.8% (49/63) | 0 / 0 / 0 | 0 / 28,204 | $0.0787 | $0.1573 | $0.4252 | 2m 23s | 0 / 0 |
| `haiku-think4k` | hard | 100.0% (200/200) | 0.0% | 39% · 100.0% (122/122) | 262 / 593 / 1,352 | 65,251 / 16,592 | $0.2158 | $0.4315 | $1.0788 | 2m 21s | 0 / 0 |
| `gpt-low` | hard | 99.0% (198/200) | 0.5% | 0% · 99.0% (198/200) | 34 / 71 / 159 | 8,126 / 2,664 | $0.0303 | $0.0606 | $0.1529 | 1m 25s | 0 / 0 |
| `gpt-high` | hard | 100.0% (200/200) | 0.0% | 0% · 100.0% (200/200) | 72 / 124 / 228 | 16,365 / 2,665 | $0.0488 | $0.0976 | $0.2441 | 2m 33s | 0 / 0 |
| `gemini-low` | harder | 100.0% (100/100) | 0.0% | 0% · 100.0% (100/100) | 167 / 231 / 382 | 16,674 / 553 | $0.0356 | $0.0713 | $0.3564 | 1m 47s | 0 / 0 |
| `gemini-medium` | harder | 100.0% (100/100) | 0.0% | 0% · 100.0% (100/100) | 216 / 312 / 429 | 22,223 / 553 | $0.0460 | $0.0921 | $0.4604 | 1m 39s | 0 / 0 |
| `gemini-high` | harder | 100.0% (100/100) | 0.0% | 0% · 100.0% (100/100) | 374 / 559 / 705 | 39,216 / 558 | $0.0779 | $0.1558 | $0.7791 | 1m 17s | 0 / 0 |
| `haiku-off` | harder | 98.0% (98/100) | 1.0% | 100% · n/a | 0 / 0 / 0 | 0 / 26,357 | $0.0708 | $0.1416 | $0.7223 | 2m 13s | 0 / 0 |
| `haiku-think4k` | harder | 100.0% (100/100) | 0.0% | 83% · 100.0% (17/17) | 392 / 548 / 2,110 | 42,739 / 19,951 | $0.1631 | $0.3262 | $1.6312 | 2m 09s | 0 / 0 |
| `gpt-low` | harder | 100.0% (100/100) | 0.0% | 0% · 100.0% (100/100) | 53 / 94 / 423 | 6,512 / 1,366 | $0.0213 | $0.0425 | $0.2126 | 3m 54s | 0 / 0 |
| `gpt-high` | harder | 100.0% (100/100) | 0.0% | 0% · 100.0% (100/100) | 100 / 216 / 1,121 | 13,502 / 1,379 | $0.0370 | $0.0740 | $0.3702 | 2m 52s | 0 / 0 |
| `gemini-low` | compute | 96.0% (96/100) | – | 0% · 96.0% (96/100) | 666 / 1,497 / 2,317 | 76,780 / 631 | $0.1484 | $0.2968 | $1.5458 | 1m 57s | 0 / 0 |
| `gemini-medium` | compute | 99.0% (99/100) | – | 0% · 99.0% (99/100) | 1,027 / 2,686 / 10,099 | 151,307 / 630 | $0.2881 | $0.5763 | $2.9105 | 2m 37s | 0 / 0 |
| `gemini-high` | compute | 100.0% (100/100) | – | 0% · 100.0% (100/100) | 2,032 / 6,443 / 35,290 | 364,292 / 626 | $0.6875 | $1.3750 | $6.8748 | 5m 33s | 0 / 0 |
| `haiku-off` | compute | 75.0% (75/100) | – | 100% · n/a | 0 / 0 / 0 | 0 / 73,668 | $0.1888 | $0.3776 | $2.5170 | 2m 12s | 0 / 0 |
| `haiku-think4k` | compute | 84.0% (84/100) | – | 89% · 100.0% (11/11) | 1,246 / 2,672 / 4,231 | 146,584 / 44,913 | $0.4848 | $0.9697 | $5.7720 | 2m 21s | 0 / 0 |
| `gpt-low` | compute | 87.0% (87/100) | – | 0% · 87.0% (87/100) | 288 / 819 / 5,994 | 44,124 / 1,585 | $0.1063 | $0.2126 | $1.2216 | 3m 19s | 0 / 0 |
| `gpt-high` | compute | 95.0% (95/100) | – | 0% · 95.0% (95/100) | 584 / 1,824 / 15,931 | 120,959 / 2,455 | $0.2811 | $0.5622 | $2.9591 | 2m 19s | 0 / 0 |

## Low → high, same model, same items

| Step | Task | Flips: wrong→right / right→wrong | Net | Extra cost (batch) | $ per extra correct (batch) | $ per extra correct (standard) |
|---|---|---|---|---|---|---|
| `gemini-low` → `gemini-high` | easy | +5 / −4 | +1 | $0.4715 | $0.4715 | $0.9430 |
| `gemini-low` → `gemini-high` | hard | +0 / −0 | +0 | $0.0536 | no gain | no gain |
| `gemini-low` → `gemini-high` | harder | +0 / −0 | +0 | $0.0423 | no gain | no gain |
| `gemini-low` → `gemini-high` | compute | +4 / −0 | +4 | $0.5391 | $0.1348 | $0.2695 |
| `gemini-low` → `gemini-medium` | easy | +2 / −5 | -3 | $0.2576 | no gain | no gain |
| `gemini-low` → `gemini-medium` | hard | +0 / −0 | +0 | $0.0146 | no gain | no gain |
| `gemini-low` → `gemini-medium` | harder | +0 / −0 | +0 | $0.0104 | no gain | no gain |
| `gemini-low` → `gemini-medium` | compute | +3 / −0 | +3 | $0.1397 | $0.0466 | $0.0932 |
| `gemini-medium` → `gemini-high` | easy | +6 / −2 | +4 | $0.2139 | $0.0535 | $0.1070 |
| `gemini-medium` → `gemini-high` | hard | +0 / −0 | +0 | $0.0390 | no gain | no gain |
| `gemini-medium` → `gemini-high` | harder | +0 / −0 | +0 | $0.0319 | no gain | no gain |
| `gemini-medium` → `gemini-high` | compute | +1 / −0 | +1 | $0.3993 | $0.3993 | $0.7987 |
| `haiku-off` → `haiku-think4k` | easy | +17 / −27 | -10 | $0.3398 | no gain | no gain |
| `haiku-off` → `haiku-think4k` | hard | +15 / −0 | +15 | $0.1371 | $0.0091 | $0.0183 |
| `haiku-off` → `haiku-think4k` | harder | +2 / −0 | +2 | $0.0923 | $0.0462 | $0.0923 |
| `haiku-off` → `haiku-think4k` | compute | +15 / −6 | +9 | $0.2961 | $0.0329 | $0.0658 |
| `gpt-low` → `gpt-high` | easy | +1 / −8 | -7 | $0.0555 | no gain | no gain |
| `gpt-low` → `gpt-high` | hard | +2 / −0 | +2 | $0.0185 | $0.0093 | $0.0185 |
| `gpt-low` → `gpt-high` | harder | +0 / −0 | +0 | $0.0158 | no gain | no gain |
| `gpt-low` → `gpt-high` | compute | +12 / −4 | +8 | $0.1748 | $0.0219 | $0.0437 |

Total spend: $4.86 in batches (at batch prices) plus $1.31 for the sync samples (at standard prices).

## How to read this

- **Accuracy** counts every item in the dataset; a failed, expired or unparseable response counts as wrong. Easy = ticket label matches; hard, harder and compute = the number on the final `ANSWER:` line matches the computed key (relative tolerance 1e-4, so `$0.05`, `0.050` and `0.05` all match).
- **Tasks**: `easy` = 1,000 support tickets; `hard` = 200 one-step trap questions (bat and ball, lily pad, ...); `harder` = 100 multi-step trap questions (base rates, chained percentages, clock angles, ...), added after the sync sample showed `hard` at ceiling for most configs; `compute` = 100 questions needing long exact computation (constrained counting, days between dates, digit sums of large powers, ...), added when `harder` was at ceiling too. Compute items have no trap answer.
- **Fell for trap** (hard and harder): share of items where the model gave the computed intuitive wrong answer (e.g. $0.10 for the ball). Wrong answers that are not the trap are neither correct nor trapped.
- **Thinking / answer tokens** come from each provider's usage fields: Anthropic `usage.output_tokens_details.thinking_tokens`, OpenAI `usage.completion_tokens_details.reasoning_tokens`, Gemini `usage_metadata.thoughts_token_count`. Answer = billed output − thinking. Both are billed at the output rate. The per-request spread uses successful requests only.
- **Batch / standard cost**: the same measured tokens priced at the batch and at the standard list price in `prices.yaml`. Standard cost is what the same requests would have cost synchronously, not a separate bill.
- **$ per 1k correct** = batch cost ÷ correct answers × 1,000.
- **Flips** compare the two settings item by item. **$ per extra correct** = (cost_high − cost_low) ÷ (correct_high − correct_low); "no gain" when the higher setting got no more right.
- **Truncated** = the provider reported hitting the output cap (`max_tokens` / `length` / `MAX_TOKENS`); such responses are graded as returned.
- **Batch turnaround** is provider creation time to provider end time. Batches were submitted back to back, not simultaneously; one run each.
- **Visible working** (hard, harder, compute): their prompt asks for the `ANSWER:` line only, but models sometimes write their working in the reply anyway. A reply counts as visible working when more than 40 characters remain after removing its answer line; the rate is over successful replies. The accuracy after the dot is on the answer-only replies alone. So `haiku-off` means *no extended thinking*, not *no reasoning*: where its visible-working rate is high, the off→on step compares visible against hidden reasoning. Visible working is billed and counted as answer tokens, so costs are unaffected.
- Each config was run once; sampling is left at provider defaults. Differences of a few items on the 200-item hard set or the 100-item harder and compute sets are within run-to-run noise.

More: `details.md` (per-family accuracy, top thinking items, latency, checks), `results.csv` (for charts), `spot_check.md` (graded replies to read by eye).
