# Fable 5.2 vs Opus 5.5 token-use probe, v2

8 configs × 45 prompts × 3 repeats = 1,080 requests through the Message Batches API, following [PLAN.md](../PLAN.md), which was written before the run. Models `claude-fable-5-2` and `claude-opus-5-5` at `output_config.effort` low / medium / high / xhigh, no `thinking` parameter, `max_tokens` 64,000. 30 reasoning problems with keys checked two ways; 15 Python tasks graded by running hidden tests. Output tokens are billed output, thinking included.

**Total batch cost: $16.61.**

No failed, refused or truncated requests; every response reported its thinking-token count.

## Fable ÷ Opus output tokens per prompt

Geometric mean of per-prompt ratios (a typical prompt) and ratio of totals (a bill), each with its 95% bootstrap interval. Reading rule from PLAN.md, applied to the geometric-mean interval: above 1.25 = Fable more, below 0.8 = Fable fewer, inside 0.8–1.25 = about the same, otherwise not settled.

**All 45 prompts**

| Comparison | Per prompt (geo mean) | 95% interval | Totals | 95% interval | Reading |
|---|---:|---:|---:|---:|---|
| Fable low ÷ Opus low | 0.88× | 0.78–1.00 | 0.92× | 0.82–1.03 | not settled |
| Fable medium ÷ Opus medium | 0.78× | 0.72–0.85 | 0.80× | 0.74–0.86 | not settled |
| Fable high ÷ Opus high | 0.96× | 0.89–1.05 | 1.00× | 0.91–1.10 | about the same |
| Fable xhigh ÷ Opus xhigh | 1.12× | 0.99–1.27 | 1.24× | 1.04–1.48 | not settled |
| **Defaults: Fable high ÷ Opus medium** | 1.06× | 0.97–1.17 | 1.08× | 0.99–1.19 | about the same |

**Reasoning**

| Comparison | Per prompt (geo mean) | 95% interval | Totals | 95% interval | Reading |
|---|---:|---:|---:|---:|---|
| Fable low ÷ Opus low | 0.76× | 0.66–0.86 | 0.82× | 0.73–0.93 | not settled |
| Fable medium ÷ Opus medium | 0.70× | 0.65–0.76 | 0.75× | 0.70–0.80 | Fable fewer |
| Fable high ÷ Opus high | 0.84× | 0.79–0.89 | 0.87× | 0.82–0.92 | not settled |
| Fable xhigh ÷ Opus xhigh | 0.89× | 0.83–0.95 | 0.91× | 0.84–0.99 | about the same |
| **Defaults: Fable high ÷ Opus medium** | 0.89× | 0.84–0.94 | 0.92× | 0.87–0.98 | about the same |

**Coding**

| Comparison | Per prompt (geo mean) | 95% interval | Totals | 95% interval | Reading |
|---|---:|---:|---:|---:|---|
| Fable low ÷ Opus low | 1.20× | 1.01–1.45 | 1.24× | 1.02–1.54 | not settled |
| Fable medium ÷ Opus medium | 0.97× | 0.84–1.12 | 0.94× | 0.77–1.13 | about the same |
| Fable high ÷ Opus high | 1.27× | 1.09–1.47 | 1.36× | 1.16–1.55 | not settled |
| Fable xhigh ÷ Opus xhigh | 1.76× | 1.46–2.20 | 1.99× | 1.58–2.53 | Fable more |
| **Defaults: Fable high ÷ Opus medium** | 1.49× | 1.29–1.73 | 1.54× | 1.35–1.80 | Fable more |

## Each step down in effort

Lower effort ÷ higher effort, output tokens per prompt (below 1 = fewer tokens). Accuracy is the share of all runs correct.

| Model | Step | Per prompt (geo mean) | 95% interval | Totals | 95% interval | Accuracy |
|---|---|---:|---:|---:|---:|---|
| Fable 5.2 | xhigh → high | 0.70× | 0.63–0.76 | 0.64× | 0.56–0.74 | 100% → 100% |
| Fable 5.2 | high → medium | 0.74× | 0.69–0.79 | 0.74× | 0.68–0.80 | 100% → 100% |
| Fable 5.2 | medium → low | 0.92× | 0.87–0.98 | 0.94× | 0.89–0.99 | 100% → 100% |
| Opus 5.5 | xhigh → high | 0.81× | 0.76–0.86 | 0.80× | 0.75–0.85 | 100% → 100% |
| Opus 5.5 | high → medium | 0.91× | 0.87–0.95 | 0.92× | 0.88–0.97 | 100% → 100% |
| Opus 5.5 | medium → low | 0.82× | 0.75–0.88 | 0.82× | 0.75–0.88 | 100% → 99% |

## Per config

| Config | Output / request: mean | median | p90 | max | Thinking / request | Accuracy (95% interval) | Reasoning | Coding | Batch cost | Cost per right answer | Run-to-run variation |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| fable-low | 700 | 588 | 1,289 | 2,156 | 256 | 100% (97–100%) | 90/90 | 45/45 | $1.97 | $0.0146 | 6% |
| fable-medium | 742 | 679 | 1,281 | 2,146 | 319 | 100% (97–100%) | 90/90 | 45/45 | $2.08 | $0.0154 | 9% |
| fable-high (default) | 1,003 | 862 | 1,893 | 2,858 | 527 | 100% (97–100%) | 90/90 | 45/45 | $2.79 | $0.0206 | 8% |
| fable-xhigh | 1,557 | 1,174 | 2,893 | 10,204 | 1,034 | 100% (97–100%) | 90/90 | 45/45 | $4.28 | $0.0317 | 9% |
| opus-low | 764 | 706 | 1,217 | 2,206 | 236 | 99% (96–100%) | 89/90 | 45/45 | $1.07 | $0.0080 | 7% |
| opus-medium (default) | 929 | 800 | 1,558 | 2,646 | 363 | 100% (97–100%) | 90/90 | 45/45 | $1.29 | $0.0096 | 8% |
| opus-high | 1,007 | 896 | 1,573 | 2,965 | 420 | 100% (97–100%) | 90/90 | 45/45 | $1.40 | $0.0104 | 8% |
| opus-xhigh | 1,260 | 1,052 | 2,238 | 3,801 | 642 | 100% (97–100%) | 90/90 | 45/45 | $1.74 | $0.0129 | 9% |

Run-to-run variation is the median, over prompts, of the coefficient of variation of output tokens across the 3 repeats.

## Batches

| Config | Batch id | Ended as | Succeeded | Errored | Expired | Canceled | Turnaround |
|---|---|---|---:|---:|---:|---:|---|
| fable-low | `msgbatch_01DC1QCpAuMZuUMa4nmubQGg` | ended | 135 | 0 | 0 | 0 | 1m 20s |
| fable-medium | `msgbatch_01LMivkw9a1BCaegouMPw6hR` | ended | 135 | 0 | 0 | 0 | 1m 19s |
| fable-high | `msgbatch_01SjmmFnNQ374MWSWPmRxA6j` | ended | 135 | 0 | 0 | 0 | 1m 18s |
| fable-xhigh | `msgbatch_0134HGxdHLtF8VPJsg1z8pFh` | ended | 135 | 0 | 0 | 0 | 2m 19s |
| opus-low | `msgbatch_01Wy1rV8ptt62dPD9YW6GmjX` | ended | 135 | 0 | 0 | 0 | 2m 18s |
| opus-medium | `msgbatch_01L2nHScfE5P81UChJ9kyjxQ` | ended | 135 | 0 | 0 | 0 | 2m 14s |
| opus-high | `msgbatch_01PL8116xCPgdXhkrMuAMJvR` | ended | 135 | 0 | 0 | 0 | 2m 06s |
| opus-xhigh | `msgbatch_01FTU76TpDVkM8THSZSPVoe4` | ended | 135 | 0 | 0 | 0 | 2m 17s |

Turnaround is the API's `created_at` to `ended_at`.

## Prompts

The 45 prompts and their keys are in `data/items.json`; generators and tests in `reasoning2.py` and `coding2.py`.

| Set | Prompts |
|---|---|
| Reasoning (30) | `r-dice-1`, `r-dice-2`, `r-dice-3`, `r-jos-1`, `r-jos-2`, `r-jos-3`, `r-grid-1`, `r-grid-2`, `r-grid-3`, `r-coprime-1`, `r-coprime-2`, `r-coprime-3`, `r-fri13-1`, `r-fri13-2`, `r-fri13-3`, `r-base-1`, `r-base-2`, `r-base-3`, `r-divsum-1`, `r-divsum-2`, `r-divsum-3`, `r-parts-1`, `r-parts-2`, `r-parts-3`, `r-stairs-1`, `r-stairs-2`, `r-stairs-3`, `r-tower-1`, `r-tower-2`, `r-tower-3` |
| Coding (15) | `k-merge`, `k-duration`, `k-lru`, `k-roman`, `k-justify`, `k-topo`, `k-calc`, `k-semver`, `k-median`, `k-dijkstra`, `k-bsearch`, `k-csv`, `k-bizdays`, `k-flatten`, `k-topwords` |

## Totals check

`checks/verify_totals2.py`, recomputed from the raw API responses:

```
fable-low      135 rows  in   18,984  out     94,551  thinking     34,516  $1.9670  OK
fable-medium   135 rows  in   18,984  out    100,163  thinking     43,021  $2.0792  OK
fable-high     135 rows  in   18,984  out    135,455  thinking     71,140  $2.7850  OK
fable-xhigh    135 rows  in   18,984  out    210,138  thinking    139,525  $4.2787  OK
opus-low       135 rows  in   18,984  out    103,132  thinking     31,798  $1.0693  OK
opus-medium    135 rows  in   18,984  out    125,481  thinking     48,996  $1.2928  OK
opus-high      135 rows  in   18,984  out    135,960  thinking     56,724  $1.3976  OK
opus-xhigh     135 rows  in   18,984  out    170,123  thinking     86,718  $1.7392  OK
all           1080 rows, total $16.6087 vs report $16.6087: OK
RESULT: PASS
```

## Deviations from the plan

- `k-bizdays`: one test assertion was removed after the run and every reply regraded. It expected 1 business day after Sunday 2026-12-27 to be Tuesday 2026-12-29, because the reference rolls a non-business start forward before counting. The spec doesn't say that, the buggy function in the prompt returns Monday, and 19 of 24 replies (both models, every effort) returned Monday. The other 7 assertions are unchanged. Token counts and ratios are not affected; only accuracy is.

Check added after the run: the same comparisons with `k-bizdays` left out, since it drew the largest replies (up to 10,204 output tokens for Fable xhigh) and had a test removed. Readings that change are marked.

| Comparison | All prompts | Reading | Coding | Reading |
|---|---:|---|---:|---|
| Fable low ÷ Opus low | 0.87× (0.77–0.98) | not settled | 1.16× (0.98–1.40) | not settled |
| Fable medium ÷ Opus medium | 0.77× (0.71–0.83) | not settled | 0.94× (0.82–1.05) | about the same |
| Fable high ÷ Opus high | 0.95× (0.87–1.03) | about the same | 1.23× (1.06–1.42) | not settled |
| Fable xhigh ÷ Opus xhigh | 1.08× (0.97–1.20) | about the same (was not settled) | 1.63× (1.41–1.91) | Fable more |
| Defaults: Fable high ÷ Opus medium | 1.04× (0.95–1.14) | about the same | 1.44× (1.25–1.64) | not settled (was Fable more) |

## Limits

- Single-turn prompts written or generated for this probe: no long contexts, tool calls or multi-turn agent sessions, and no real team data.
- 45 prompts × 3 repeats. Intervals reflect variation across these prompts, not across every kind of work.
- Accuracy was at the ceiling (1,079 of 1,080 runs correct), so this measures token use and cost only. It cannot say whether Fable's extra tokens buy better answers on harder work, where Opus might fail.
