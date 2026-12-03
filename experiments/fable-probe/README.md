# Fable 5.2 vs Opus 5.5 token-use probe

Does Claude Fable 5.2 use many more tokens than Claude Opus 5.5 on the same prompts, does
lowering effort cut Fable's tokens, and how far apart are the two at their default settings?

- **Configs (6):** `claude-fable-5-2` and `claude-opus-5-5`, each at `output_config.effort`
  `low`, `medium` and `high`. No `thinking` parameter: neither model can turn thinking off
  (`{type: "disabled"}` and `budget_tokens` both return 400), so effort is the only control.
  Defaults: Fable `high`, Opus 5.5 `medium`.
- **Prompts (20, the same for every config):** 5 from each task set of
  [experiments/thinking](../thinking/): support tickets, one-step traps, multi-step traps and
  compute, each from a different family (tickets: a different label), seeded. The ids are in
  [data/items.json](data/items.json).
- **Requests:** 120 through the Message Batches API, one batch per config, `max_tokens`
  32,000. Truncated (`max_tokens`) and refused (`refusal`) responses are flagged and counted
  wrong. No refusal `fallbacks`: Batches rejects them, and they would mix two models' tokens.
- **Prices:** batch $4 / $20 (Fable) and $2 / $10 (Opus 5.5) per million input / output
  tokens, in `prices.yaml` (`anthropic-fable`, `anthropic-opus`). Thinking is billed as output.
- **Thinking tokens:** `usage.output_tokens_details.thinking_tokens` on each response.

## Run

```bash
python experiments/fable-probe/probe.py items      # already done; writes data/items.json
python experiments/fable-probe/probe.py sample     # 2 sync requests per config + estimate
python experiments/fable-probe/probe.py submit     # asks; refuses if the estimate is over $10
python experiments/fable-probe/probe.py poll       # waits, downloads, writes results/
```

Fable 5.2 needs 30-day data retention; an organization on zero data retention gets a 400.

## Output

| File | Contents |
|---|---|
| `results/summary.md` | thinking tokens per request (median, p90, max; overall and per task set), Fable ÷ Opus ratios at each effort and at the defaults, the cut from each step down in effort, accuracy, cost, cost per right answer, batch turnaround and failures, totals check |
| `results/results.csv` | one row per config |
| `results/requests.csv` | one row per request |
| `results/state.json`, `estimate.json` | batch ids and times; the pre-submit estimate |
| `results/raw/` | full API responses (not in git) |

## Checks

| Script | What it checks |
|---|---|
| `checks/offline_dryrun.py` | no API calls: builds all 120 batch requests and checks them; runs synthetic responses (with a refusal, a truncation, an error and a missing thinking count) through parsing, the report and the totals check |
| `checks/verify_totals.py` | recomputes token and cost totals per config from the raw API `usage` blocks and compares them with the report; also row counts, duplicate ids, the item list and batch counts. `probe_report.py` runs it and writes the verdict into the summary |

## Limits

20 short single-turn prompts per config can show a large gap between the models, not a small
one, and say nothing about long agent or coding sessions. One run per config, no repeats.
