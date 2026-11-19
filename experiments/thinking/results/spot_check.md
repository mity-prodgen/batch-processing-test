# Grading spot check

20 random graded responses per task (seed 99), drawn across all configs. Read each row: does `parsed` match what the reply says, and is `correct` right given `expected`?

## easy

| config | id | reply (last 120 chars) | parsed | expected | correct | trap | visible working |
|---|---|---|---|---|---|---|---|
| haiku-off | t-0310 | billing | billing | billing | True | None | – |
| haiku-off | t-0120 | account | account | account | True | None | – |
| gemini-medium | t-0640 | technical | technical | technical | True | None | – |
| haiku-think4k | t-0911 | billing | billing | billing | True | None | – |
| gemini-medium | t-0465 | technical | technical | technical | True | None | – |
| gemini-medium | t-0887 | technical | technical | technical | True | None | – |
| gemini-high | t-0036 | shipping | shipping | shipping | True | None | – |
| gemini-medium | t-0092 | account | account | account | True | None | – |
| gpt-high | t-0225 | shipping | shipping | shipping | True | None | – |
| gemini-low | t-0710 | account | account | account | True | None | – |
| gemini-high | t-0058 | billing | billing | billing | True | None | – |
| gpt-low | t-0973 | technical | technical | technical | True | None | – |
| haiku-off | t-0139 | account | account | account | True | None | – |
| haiku-think4k | t-0349 | technical | technical | technical | True | None | – |
| gpt-low | t-0606 | shipping | shipping | shipping | True | None | – |
| gpt-low | t-0739 | account | account | account | True | None | – |
| haiku-think4k | t-0413 | shipping | shipping | shipping | True | None | – |
| gemini-low | t-0736 | shipping | shipping | shipping | True | None | – |
| gpt-low | t-0112 | technical | technical | technical | True | None | – |
| haiku-think4k | t-0009 | billing | billing | billing | True | None | – |

## hard

| config | id | reply (last 120 chars) | parsed | expected | correct | trap | visible working |
|---|---|---|---|---|---|---|---|
| gemini-high | h-009 | ANSWER: 0.76 | 0.76 | 0.76 | True | False | False |
| haiku-think4k | h-064 | ANSWER: -4 | -4.0 | -4 | True | False | False |
| gpt-high | h-056 | ANSWER: 38 | 38.0 | 38 | True | False | False |
| gpt-high | h-006 | ANSWER: 0.31 | 0.31 | 0.31 | True | False | False |
| gemini-high | h-044 | ANSWER: 17 | 17.0 | 17 | True | False | False |
| haiku-off | h-166 | ANSWER: 42 | 42.0 | 50 | False | False | False |
| haiku-off | h-195 |   ⏎ If 2 cuts take 18 minutes, then each cut takes 18/2 = 9 minutes. ⏎  ⏎ For 8 cuts: 8 × 9 = 72 minutes ⏎  ⏎ ANSWER: 72 | 72.0 | 72 | True | False | True |
| gpt-high | h-198 | ANSWER: 54 | 54.0 | 54 | True | False | False |
| gemini-high | h-036 | ANSWER: 20 | 20.0 | 20 | True | False | False |
| gemini-medium | h-112 | ANSWER: 5 | 5.0 | 5 | True | False | False |
| haiku-think4k | h-146 | ANSWER: 215 | 215.0 | 215 | True | False | False |
| gpt-high | h-153 | ANSWER: 58 | 58.0 | 58 | True | False | False |
| gemini-medium | h-167 | ANSWER: 105 | 105.0 | 105 | True | False | False |
| gpt-low | h-162 | ANSWER: 65 | 65.0 | 65 | True | False | False |
| haiku-off | h-094 | d/12 = 3d/12 = d/4 hours ⏎  ⏎ Average speed = Total distance / Total time = 2d / (d/4) = 2d × 4/d = 8 mph ⏎  ⏎ ANSWER: 8 | 8.0 | 8 | True | False | True |
| gemini-low | h-170 | ANSWER: 41 | 41.0 | 41 | True | False | False |
| gpt-low | h-083 | ANSWER: 80 | 80.0 | 80 | True | False | False |
| gpt-high | h-188 | ANSWER: 20 | 20.0 | 20 | True | False | False |
| gemini-low | h-180 | ANSWER: 20 | 20.0 | 20 | True | False | False |
| haiku-think4k | h-161 | ANSWER: 15 | 15.0 | 15 | True | False | False |

## harder

| config | id | reply (last 120 chars) | parsed | expected | correct | trap | visible working |
|---|---|---|---|---|---|---|---|
| haiku-off | x-024 |  the tank is filled per hour, then the time to fill the entire tank is: ⏎ 1 ÷ (5/18) = 18/5 = 3.6 hours ⏎  ⏎ ANSWER: 3.6 | 3.6 | 3.6 | True | False | True |
| haiku-think4k | x-013 | ANSWER: 62.4 | 62.4 | 62.4 | True | False | False |
| gemini-low | x-044 | ANSWER: 13 | 13.0 | 13 | True | False | False |
| gemini-high | x-076 | ANSWER: 15 | 15.0 | 15 | True | False | False |
| gpt-low | x-072 | ANSWER: 28 | 28.0 | 28 | True | False | False |
| gemini-low | x-008 | ANSWER: 25 | 25.0 | 25 | True | False | False |
| haiku-think4k | x-036 | ation:** ⏎ - Train 1: 60 × 5.2 = 312 km ⏎ - Train 2: 40 × 4.45 = 178 km ⏎ - Total: 312 + 178 = 490 km ✓ ⏎  ⏎ ANSWER: 5.2 | 5.2 | 5.2 | True | False | True |
| gemini-high | x-009 | ANSWER: 62.5 | 62.5 | 62.5 | True | False | False |
| haiku-off | x-072 | ut getting any green socks. ⏎  ⏎ Then, the next sock I draw (the 14 + 13 + 1 = 28th sock) must be green. ⏎  ⏎ ANSWER: 28 | 28.0 | 28 | True | False | True |
| gpt-low | x-048 | ANSWER: 2 | 2.0 | 2 | True | False | False |
| gemini-low | x-083 | ANSWER: 189 | 189.0 | 189 | True | False | False |
| haiku-think4k | x-074 | xt sock (14th) must be white, grey, or brown (black is exhausted), giving me the 5th sock of that color. ⏎  ⏎ ANSWER: 14 | 14.0 | 14 | True | False | True |
| gpt-low | x-032 | ANSWER: 1.55 | 1.55 | 1.55 | True | False | False |
| gemini-high | x-003 | ANSWER: 25 | 25.0 | 25 | True | False | False |
| gpt-high | x-021 | ANSWER: 9 | 9.0 | 9 | True | False | False |
| gemini-low | x-053 | ANSWER: 8.5 | 8.5 | 8.5 | True | False | False |
| haiku-off | x-067 | erify: ⏎ - Downstream: (28 + 12) × 1.8 = 40 × 1.8 = 72 ✓ ⏎ - Upstream: (28 - 12) × 4.5 = 16 × 4.5 = 72 ✓ ⏎  ⏎ ANSWER: 12 | 12.0 | 12 | True | False | True |
| gemini-medium | x-033 | ANSWER: 2.1 | 2.1 | 2.1 | True | False | False |
| gemini-high | x-022 | ANSWER: 4 | 4.0 | 4 | True | False | False |
| gemini-medium | x-065 | ANSWER: 3 | 3.0 | 3 | True | False | False |

## compute

| config | id | reply (last 120 chars) | parsed | expected | correct | trap | visible working |
|---|---|---|---|---|---|---|---|
| haiku-think4k | c-053 | → 106 → 53 → 160 → 80 → 40 → 20 → 10 → 5 → 16 → 8 → 4 → 2 → 1 ⏎  ⏎ Counting the steps taken to reach 1: ⏎  ⏎ ANSWER: 116 | 116.0 | 116 | True | None | True |
| gpt-high | c-010 | ANSWER: 335 | 335.0 | 335 | True | None | False |
| gemini-medium | c-082 | ANSWER: 115 | 115.0 | 115 | True | None | False |
| gpt-low | c-016 | ANSWER: 864 | 864.0 | 864 | True | None | False |
| gpt-high | c-077 | ANSWER: 382 | 382.0 | 382 | True | None | False |
| gemini-medium | c-081 | ANSWER: 52 | 52.0 | 52 | True | None | False |
| gemini-low | c-038 | ANSWER: 4466 | 4466.0 | 4466 | True | None | False |
| gemini-medium | c-013 | ANSWER: 547 | 547.0 | 547 | True | None | False |
| gemini-low | c-024 | ANSWER: 267 | 267.0 | 267 | True | None | False |
| gemini-medium | c-076 | ANSWER: 343 | 343.0 | 343 | True | None | False |
| haiku-think4k | c-086 | 60,353,203 are: 1, 0, 4, 6, 0, 3, 5, 3, 2, 0, 3 ⏎  ⏎ Sum: 1 + 0 + 4 + 6 + 0 + 3 + 5 + 3 + 2 + 0 + 3 = 27 ⏎  ⏎ ANSWER: 27 | 27.0 | 27 | True | None | True |
| haiku-think4k | c-030 | ANSWER: 33705 | 33705.0 | 33705 | True | None | False |
| gemini-low | c-084 | ANSWER: 27 | 27.0 | 27 | True | None | False |
| haiku-think4k | c-036 |  + 31 + 30 + 31 + 30 + 31 + 31 + 30 + 31 + 30 + 19 = 301 days ⏎  ⏎ **Total: 5,479 + 301 = 5,780 days** ⏎  ⏎ ANSWER: 5780 | 5780.0 | 5780 | True | None | True |
| gpt-high | c-048 | ANSWER: 211 | 211.0 | 211 | True | None | False |
| gemini-low | c-089 | ANSWER: 79 | 79.0 | 79 | True | None | False |
| gemini-medium | c-047 | ANSWER: 201 | 201.0 | 201 | True | None | False |
| haiku-off | c-018 |  72 ⏎  ⏎ **Step 3: Final answer.** ⏎  ⏎ Numbers divisible by 6 or 7, but not by 17: 1,246 - 72 = 1,174 ⏎  ⏎ ANSWER: 1174 | 1174.0 | 1175 | False | None | True |
| gpt-high | c-033 | ANSWER: 3272 | 3272.0 | 3272 | True | None | False |
| gemini-low | c-006 | ANSWER: 600 | 600.0 | 600 | True | None | False |
