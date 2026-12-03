# Fable 5.2 vs Opus 5.5 token-use probe, v2

v1 ([../README.md](../README.md)) used 20 short prompts that every config got right, so it
could only say "about the same on easy prompts". v2 uses harder prompts, coding tasks graded by
tests, natural prompts, 3 repeats and bootstrap intervals. The design and the reading rule were
fixed in [PLAN.md](PLAN.md) before anything ran.

- **8 configs:** `claude-fable-5-2` and `claude-opus-5-5` at `output_config.effort` low,
  medium, high and xhigh. No `thinking` parameter; `max_tokens` 64,000.
- **45 prompts:** 30 reasoning problems ([reasoning2.py](reasoning2.py); 10 families, integer
  keys computed in code and checked a second way) and 15 Python tasks ([coding2.py](coding2.py);
  10 from a spec, 5 bug fixes, graded by hidden tests).
- **3 repeats** of every prompt: 1,080 requests, one Message Batches batch per config.

## Run

```bash
python experiments/fable-probe/v2/probe2.py items     # done; writes data/items.json
python experiments/fable-probe/v2/probe2.py sample    # 4 sync requests per config + estimate
python experiments/fable-probe/v2/probe2.py submit    # asks; refuses over --budget (default $10)
python experiments/fable-probe/v2/probe2.py poll      # waits, grades, writes results/
```

Coding replies are graded by running the model's code with the tests in a separate
`python -I` process, in an empty temporary folder, with a 20-second limit and CPU and file-size
limits. It runs on the machine doing the grading, so run `poll` and `report` somewhere you are
comfortable running generated code.

## Checks

| Script | What it checks |
|---|---|
| `checks/check_reasoning_keys.py` | every reasoning key recomputed by an independent method (closed form, inclusion–exclusion, brute force or a different algorithm); a corrupted key is caught |
| `checks/check_coding_refs.py` | each reference solution passes its tests; each buggy version, and a plausible wrong answer for each spec task, fails; the grader handles a missing code block and an endless loop |
| `checks/offline_dryrun2.py` | no API calls: all 1,080 payloads; synthetic results with known ratios (2.00×, 4.00×, 0.50×) come out exactly, with real test execution, flags, the reading rule and the totals check |
| `checks/verify_totals2.py` | token, cost and correct-answer totals recomputed from the raw API `usage`, one row per prompt × repeat; `report2.py` writes its verdict into the summary |

Grading is exact for the integer answers. The dry run caught that the earlier experiments'
tolerance (relative 1e-4) would accept an off-by-one answer on large keys; rechecking their raw
results found no such case (every numeric answer graded correct matched exactly).

## Output

`results/summary.md` (ratios with intervals and readings, steps down in effort, per-config
accuracy and cost, batches, totals check), `results/results.csv`, `results/requests.csv`,
`results/state.json`, `results/estimate.json`; raw responses in `results/raw/` (not in git).
