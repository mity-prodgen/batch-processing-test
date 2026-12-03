# Fable 5.2 vs Opus 5.5 token-use probe, v2: plan (written before any run)

v1 ([../results/summary.md](../results/summary.md)) used 20 short prompts that every config
answered correctly. Replies were mostly under 200 tokens and one prompt decided the main ratio.
v2 is designed so that the extra tokens have something to buy, and so the result comes with
error bars. Everything below is fixed before the batches are submitted.

## Question

On hard reasoning and coding prompts, how many output tokens does Claude Fable 5.2 use per
prompt relative to Claude Opus 5.5 (a) at the same effort level and (b) at each model's default
effort (Fable `high`, Opus 5.5 `medium`), and what does each step down in effort save?

## Design

- **Models and effort (8 configs):** `claude-fable-5-2` and `claude-opus-5-5` at
  `output_config.effort` `low`, `medium`, `high` and `xhigh`. No `thinking` parameter (thinking
  can't be turned off on either model). `max_tokens` 64,000.
- **Prompts (45), the same for every config:**
  - 30 reasoning problems: 10 families × 3, generated in code with a seed. Every answer is an
    integer computed in code and re-computed by a second, independent method in
    `checks/check_reasoning_keys.py`.
  - 15 Python coding tasks: 10 written from a spec, 5 fixing a given buggy function. Each is
    graded by running hidden tests locally (`checks/check_coding_refs.py` proves each reference
    solution passes and each buggy function fails).
- **Natural prompts:** no "answer only" instruction. Reasoning prompts ask for the final answer
  on a last `ANSWER:` line; coding prompts ask for the code in one block. Both models may write
  as much as they like.
- **Repeats:** every prompt runs 3 times per config, 45 × 3 × 8 = 1,080 requests, through the
  Message Batches API, one batch per config.
- **Before submitting:** 4 sync requests per config (2 reasoning, 2 coding) to check the setup
  and price the run. Submit only with an explicit go-ahead.

## Measures

- **Primary:** output tokens per prompt (billed output; thinking included), averaged over the
  3 repeats. Fable ÷ Opus is summarised two ways, each with a 95% bootstrap interval from
  resampling prompts (10,000 resamples, seed fixed):
  - the geometric mean of the per-prompt ratios (what a typical prompt shows), and
  - the ratio of totals (what a bill would show).
- Comparisons: Fable ÷ Opus at `low`, `medium`, `high`, `xhigh`, and Fable `high` ÷ Opus
  `medium` (the defaults). Each reported overall and for reasoning and coding separately.
- **Steps down in effort, per model:** `xhigh` → `high` → `medium` → `low`, same two summaries
  and intervals.
- **Secondary:** thinking tokens, accuracy (share of runs correct, with a Wilson interval), cost
  at batch prices, cost per correct answer, and run-to-run variation (median coefficient of
  variation of output tokens across the 3 repeats).
- Refused, truncated (hit `max_tokens`) and failed requests are reported and count as wrong;
  their tokens count in the totals.

## How the result will be read

For each comparison, using the geometric-mean ratio and its 95% interval:

| Interval | Reported as |
|---|---|
| entirely above 1.25 | Fable uses more output tokens |
| entirely below 0.8 | Fable uses fewer output tokens |
| entirely inside 0.8–1.25 | about the same |
| anything else | not settled by this probe |

## Limits, stated in advance

Single-turn prompts, generated or written for this probe: no long contexts, tool calls or
multi-turn agent sessions, and no real team data. The result speaks to "same prompt, same
settings", not to an organization's total usage.
