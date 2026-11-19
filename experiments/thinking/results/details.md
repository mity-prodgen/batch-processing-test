# Details

## Checks

| Check | Result | Detail |
|---|---|---|
| Token and cost totals recomputed from the raw provider usage fields | confirmed | 28 config x task pairs match |
| No request double-counted (each item exactly once per config x task; sync sample excluded from batch totals) | confirmed | every pair has exactly one row per dataset item |
| Each config x task came from its own batch | confirmed | 28 distinct batch ids |

## Hard task: accuracy by family (trap answers in brackets)

| Family | `gemini-low` | `gemini-medium` | `gemini-high` | `haiku-off` | `haiku-think4k` | `gpt-low` | `gpt-high` |
|---|---|---|---|---|---|---|---|
| bat_ball | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| lily_pad | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| machines_widgets | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| successive_percent | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| average_speed | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 19/20 (0) | 20/20 (0) |
| snail_well | 20/20 (0) | 20/20 (0) | 20/20 (0) | 19/20 (0) | 20/20 (0) | 19/20 (1) | 20/20 (0) |
| fencepost | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| potato_drying | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| age_gap | 20/20 (0) | 20/20 (0) | 20/20 (0) | 6/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |
| log_cutting | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) | 20/20 (0) |

## Harder task: accuracy by family (trap answers in brackets)

| Family | `gemini-low` | `gemini-medium` | `gemini-high` | `haiku-off` | `haiku-think4k` | `gpt-low` | `gpt-high` |
|---|---|---|---|---|---|---|---|
| base_rate | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| chained_percent | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| fill_drain | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| delayed_trains | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| three_sets | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| clock_angle | 10/10 (0) | 10/10 (0) | 10/10 (0) | 9/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| river_current | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| sock_drawer | 10/10 (0) | 10/10 (0) | 10/10 (0) | 9/10 (1) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| handshakes | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |
| required_speed | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) | 10/10 (0) |

## Compute task: accuracy by family

| Family | `gemini-low` | `gemini-medium` | `gemini-high` | `haiku-off` | `haiku-think4k` | `gpt-low` | `gpt-high` |
|---|---|---|---|---|---|---|---|
| digit_sum_count | 9/10 | 10/10 | 10/10 | 4/10 | 7/10 | 6/10 | 8/10 |
| divisible_count | 10/10 | 10/10 | 10/10 | 7/10 | 7/10 | 9/10 | 9/10 |
| running_total | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| days_between | 10/10 | 10/10 | 10/10 | 8/10 | 7/10 | 9/10 | 10/10 |
| last_digits | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 6/10 | 9/10 |
| collatz_steps | 10/10 | 10/10 | 10/10 | 4/10 | 10/10 | 10/10 | 10/10 |
| grid_paths | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| coin_ways | 10/10 | 10/10 | 10/10 | 6/10 | 8/10 | 9/10 | 10/10 |
| power_digit_sum | 7/10 | 9/10 | 10/10 | 6/10 | 5/10 | 8/10 | 9/10 |
| recurrence_term | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |

## Sync sample (side note)

| Config | Task | Requests | Latency median / max | Actual cost (standard) |
|---|---|---|---|---|
| `gemini-low` | easy | 20 | 1.62s / 3.89s | $0.0042 |
| `gemini-medium` | easy | 20 | 2.56s / 13.23s | $0.0164 |
| `gemini-high` | easy | 20 | 3.35s / 5.38s | $0.0224 |
| `haiku-off` | easy | 20 | 0.42s / 0.64s | $0.0018 |
| `haiku-think4k` | easy | 20 | 1.49s / 2.35s | $0.0148 |
| `gpt-low` | easy | 20 | 0.77s / 7.29s | $0.0026 |
| `gpt-high` | easy | 20 | 0.90s / 2.58s | $0.0048 |
| `gemini-low` | hard | 20 | 1.86s / 3.40s | $0.0092 |
| `gemini-medium` | hard | 20 | 2.24s / 3.36s | $0.0121 |
| `gemini-high` | hard | 20 | 2.77s / 3.86s | $0.0186 |
| `haiku-off` | hard | 20 | 0.78s / 4.12s | $0.0121 |
| `haiku-think4k` | hard | 20 | 2.37s / 5.37s | $0.0391 |
| `gpt-low` | hard | 20 | 0.95s / 1.95s | $0.0055 |
| `gpt-high` | hard | 20 | 1.18s / 3.48s | $0.0088 |
| `gemini-low` | harder | 20 | 2.82s / 27.23s | $0.0151 |
| `gemini-medium` | harder | 20 | 3.25s / 6.69s | $0.0209 |
| `gemini-high` | harder | 20 | 4.72s / 7.05s | $0.0366 |
| `haiku-off` | harder | 20 | 2.37s / 3.83s | $0.0295 |
| `haiku-think4k` | harder | 20 | 5.13s / 18.23s | $0.0733 |
| `gpt-low` | harder | 20 | 1.20s / 3.23s | $0.0082 |
| `gpt-high` | harder | 20 | 1.58s / 6.55s | $0.0164 |
| `gemini-low` | compute | 20 | 7.19s / 22.25s | $0.0746 |
| `gemini-medium` | compute | 20 | 8.61s / 24.42s | $0.0943 |
| `gemini-high` | compute | 20 | 14.77s / 211.95s | $0.3224 |
| `haiku-off` | compute | 20 | 5.19s / 13.67s | $0.0823 |
| `haiku-think4k` | compute | 20 | 14.97s / 26.62s | $0.2246 |
| `gpt-low` | compute | 20 | 3.25s / 6.63s | $0.0366 |
| `gpt-high` | compute | 20 | 5.02s / 39.14s | $0.1004 |

## Batches

| Config | Task | Batch id | Submitted | Ended | Turnaround | Statuses |
|---|---|---|---|---|---|---|
| `gemini-low` | easy | `batches/u4ydzyowzgx6pa0v3svb9s4icvx2c3bmgf4y` | 2026-11-19T04:25:52+00:00 | 2026-11-19T04:27:47+00:00 | 1m 55s | 1000 succeeded |
| `gemini-medium` | easy | `batches/j6e6yynlac1npwkxc5a0d6r759rqtu87yb2b` | 2026-11-19T04:26:09+00:00 | 2026-11-19T04:47:58+00:00 | 21m 49s | 1000 succeeded |
| `gemini-high` | easy | `batches/34oskjd9xy83xa840vzpk22rqqe0t7crabsh` | 2026-11-19T04:26:28+00:00 | 2026-11-19T04:28:51+00:00 | 2m 23s | 1000 succeeded |
| `haiku-off` | easy | `msgbatch_01YUua4TsYXiu2DREnPMDKS2` | 2026-11-19T04:26:45+00:00 | 2026-11-19T04:29:46+00:00 | 3m 01s | 1000 succeeded |
| `haiku-think4k` | easy | `msgbatch_01Tf67aFo8R15MDEP1wZr8uu` | 2026-11-19T04:26:49+00:00 | 2026-11-19T04:29:42+00:00 | 2m 53s | 1000 succeeded |
| `gpt-low` | easy | `batch_6afe7a8c9bfc8190b86ab6a246423975` | 2026-11-19T04:26:52+00:00 | 2026-11-19T04:30:33+00:00 | 3m 41s | 1000 succeeded |
| `gpt-high` | easy | `batch_6afe7a908338819094d80c73d6537794` | 2026-11-19T04:26:56+00:00 | 2026-11-19T04:31:13+00:00 | 4m 17s | 1000 succeeded |
| `gemini-low` | hard | `batches/7glcclywgjcz08z94319wcso4654cgyey5v1` | 2026-11-19T04:25:57+00:00 | 2026-11-19T04:27:15+00:00 | 1m 18s | 200 succeeded |
| `gemini-medium` | hard | `batches/6dxyjus0n2oydxqyb40dnvnok2zl4l5c08g0` | 2026-11-19T04:26:13+00:00 | 2026-11-19T04:27:52+00:00 | 1m 39s | 200 succeeded |
| `gemini-high` | hard | `batches/yt6eh13xdz8m6oof6jgbzt96yowl5y8nnnaq` | 2026-11-19T04:26:32+00:00 | 2026-11-19T04:28:02+00:00 | 1m 30s | 200 succeeded |
| `haiku-off` | hard | `msgbatch_01Gw7fvyUVeafWnKhLeX8P3K` | 2026-11-19T04:26:46+00:00 | 2026-11-19T04:29:09+00:00 | 2m 23s | 200 succeeded |
| `haiku-think4k` | hard | `msgbatch_01NvpsT7j1MxtqqcEgZzUzZc` | 2026-11-19T04:26:49+00:00 | 2026-11-19T04:29:10+00:00 | 2m 21s | 200 succeeded |
| `gpt-low` | hard | `batch_6afe7a8de8c08190bc71bdec08cfbc94` | 2026-11-19T04:26:53+00:00 | 2026-11-19T04:28:18+00:00 | 1m 25s | 200 succeeded |
| `gpt-high` | hard | `batch_6afe7a9133588190a388e34f812169c0` | 2026-11-19T04:26:57+00:00 | 2026-11-19T04:29:30+00:00 | 2m 33s | 200 succeeded |
| `gemini-low` | harder | `batches/2c6kr3d2snnbyyq025se75v1xvviuoqtnbtx` | 2026-11-19T04:26:01+00:00 | 2026-11-19T04:27:48+00:00 | 1m 47s | 100 succeeded |
| `gemini-medium` | harder | `batches/auhc63llell1fr3a21xrpqo0zfncek6dcjtp` | 2026-11-19T04:26:17+00:00 | 2026-11-19T04:27:56+00:00 | 1m 39s | 100 succeeded |
| `gemini-high` | harder | `batches/bdmi0a5x28k65wysh7gpgnkhcw1dppgkwm2l` | 2026-11-19T04:26:36+00:00 | 2026-11-19T04:27:53+00:00 | 1m 17s | 100 succeeded |
| `haiku-off` | harder | `msgbatch_0155pgtpzKG9qufNX6RxKVi1` | 2026-11-19T04:26:47+00:00 | 2026-11-19T04:29:00+00:00 | 2m 13s | 100 succeeded |
| `haiku-think4k` | harder | `msgbatch_01UToGAYyyMhLcJh2XfaHzzQ` | 2026-11-19T04:26:50+00:00 | 2026-11-19T04:28:59+00:00 | 2m 09s | 100 succeeded |
| `gpt-low` | harder | `batch_6afe7a8edfd88190bec5904006511167` | 2026-11-19T04:26:54+00:00 | 2026-11-19T04:30:48+00:00 | 3m 54s | 100 succeeded |
| `gpt-high` | harder | `batch_6afe7a91c578819083719a34562e256c` | 2026-11-19T04:26:57+00:00 | 2026-11-19T04:29:49+00:00 | 2m 52s | 100 succeeded |
| `gemini-low` | compute | `batches/ooxzehz0zkf5fu3u03c7ich0kd19lx3zq7wi` | 2026-11-19T04:26:05+00:00 | 2026-11-19T04:28:02+00:00 | 1m 57s | 100 succeeded |
| `gemini-medium` | compute | `batches/rj224t83adrpgv15l5puclhyuxttvbbcamfu` | 2026-11-19T04:26:23+00:00 | 2026-11-19T04:29:00+00:00 | 2m 37s | 100 succeeded |
| `gemini-high` | compute | `batches/b7fw86dz2my59zplw0jb197bblhus0kyapnp` | 2026-11-19T04:26:40+00:00 | 2026-11-19T04:32:13+00:00 | 5m 33s | 100 succeeded |
| `haiku-off` | compute | `msgbatch_014FUm69ThZPQU9efgTMuS18` | 2026-11-19T04:26:47+00:00 | 2026-11-19T04:28:59+00:00 | 2m 12s | 100 succeeded |
| `haiku-think4k` | compute | `msgbatch_012Bk4gT3psCYLgtzbTf6nDj` | 2026-11-19T04:26:50+00:00 | 2026-11-19T04:29:11+00:00 | 2m 21s | 100 succeeded |
| `gpt-low` | compute | `batch_6afe7a8fb840819086bf0132f2a8ec5c` | 2026-11-19T04:26:55+00:00 | 2026-11-19T04:30:14+00:00 | 3m 19s | 100 succeeded |
| `gpt-high` | compute | `batch_6afe7a927128819086fb5d3d734e9843` | 2026-11-19T04:26:58+00:00 | 2026-11-19T04:29:17+00:00 | 2m 19s | 100 succeeded |

## Highest thinking burn (top 10 items per config x task)

**`gemini-low` / easy**: t-0200 527 ✗, t-0646 409 ✗, t-0055 405 ✗, t-0244 260, t-0141 237 ✗, t-0108 230, t-0521 228 ✗, t-0987 214, t-0074 213, t-0957 213

**`gemini-medium` / easy**: t-0979 1,214 ✗, t-0613 1,106 ✗, t-0143 906 ✗, t-0213 698 ✗, t-0138 675 ✗, t-0642 652, t-0060 649 ✗, t-0141 634 ✗, t-0484 629 ✗, t-0859 580

**`gemini-high` / easy**: t-0055 5,865 ✗, t-0060 3,296, t-0138 1,670, t-0979 1,646 ✗, t-0642 1,610 ✗, t-0141 1,288 ✗, t-0035 1,158 ✗, t-0866 1,075 ✗, t-0430 1,036 ✗, t-0613 905 ✗

**`haiku-think4k` / easy**: t-0613 518, t-0826 431 ✗, t-0162 386, t-0580 340, t-0869 310, t-0865 306, t-0080 301, t-0201 293, t-0175 288, t-0323 284

**`gpt-low` / easy**: t-0521 49 ✗, t-0866 48 ✗, t-0035 46, t-0764 38 ✗, t-0055 34, t-0160 30, t-0143 29, t-0292 29 ✗, t-0776 28, t-0038 25

**`gpt-high` / easy**: t-0373 166, t-0430 100 ✗, t-0163 96, t-0138 92, t-0319 90, t-0580 87, t-0447 80, t-0484 79, t-0133 78, t-0521 78 ✗

**`gemini-low` / hard**: h-113 (snail_well) 323, h-101 (snail_well) 322, h-106 (snail_well) 289, h-104 (snail_well) 283, h-109 (snail_well) 263, h-115 (snail_well) 225, h-118 (snail_well) 214, h-092 (average_speed) 213, h-119 (snail_well) 207, h-099 (average_speed) 203

**`gemini-medium` / hard**: h-103 (snail_well) 356, h-101 (snail_well) 350, h-092 (average_speed) 346, h-119 (snail_well) 339, h-106 (snail_well) 327, h-113 (snail_well) 324, h-109 (snail_well) 318, h-115 (snail_well) 316, h-117 (snail_well) 314, h-093 (average_speed) 309

**`gemini-high` / hard**: h-118 (snail_well) 575, h-104 (snail_well) 544, h-115 (snail_well) 533, h-092 (average_speed) 518, h-113 (snail_well) 516, h-101 (snail_well) 503, h-083 (average_speed) 477, h-145 (potato_drying) 459, h-160 (potato_drying) 441, h-143 (potato_drying) 438

**`haiku-think4k` / hard**: h-109 (snail_well) 1,352, h-105 (snail_well) 1,091, h-101 (snail_well) 1,090, h-119 (snail_well) 1,078, h-117 (snail_well) 992, h-104 (snail_well) 984, h-114 (snail_well) 920, h-106 (snail_well) 894, h-108 (snail_well) 839, h-115 (snail_well) 795

**`gpt-low` / hard**: h-115 (snail_well) 159, h-107 (snail_well) 109, h-120 (snail_well) 104, h-101 (snail_well) 103, h-108 (snail_well) 101, h-110 (snail_well) 101, h-032 (lily_pad) 97, h-105 (snail_well) 97, h-109 (snail_well) 93, h-046 (machines_widgets) 92

**`gpt-high` / hard**: h-115 (snail_well) 228, h-032 (lily_pad) 211, h-106 (snail_well) 209, h-120 (snail_well) 176, h-031 (lily_pad) 174, h-103 (snail_well) 168, h-107 (snail_well) 167, h-114 (snail_well) 160, h-092 (average_speed) 158, h-110 (snail_well) 151

**`gemini-low` / harder**: x-076 (sock_drawer) 382, x-003 (base_rate) 337, x-007 (base_rate) 285, x-049 (three_sets) 260, x-006 (base_rate) 248, x-009 (base_rate) 243, x-001 (base_rate) 242, x-008 (base_rate) 240, x-099 (required_speed) 238, x-035 (delayed_trains) 232

**`gemini-medium` / harder**: x-006 (base_rate) 429, x-076 (sock_drawer) 385, x-073 (sock_drawer) 384, x-007 (base_rate) 370, x-009 (base_rate) 345, x-003 (base_rate) 335, x-005 (base_rate) 334, x-041 (three_sets) 326, x-001 (base_rate) 322, x-010 (base_rate) 322

**`gemini-high` / harder**: x-043 (three_sets) 705, x-050 (three_sets) 685, x-078 (sock_drawer) 684, x-046 (three_sets) 682, x-092 (required_speed) 673, x-005 (base_rate) 638, x-002 (base_rate) 623, x-003 (base_rate) 619, x-076 (sock_drawer) 597, x-001 (base_rate) 580

**`haiku-think4k` / harder**: x-076 (sock_drawer) 2,110, x-064 (river_current) 1,182, x-069 (river_current) 1,102, x-078 (sock_drawer) 779, x-079 (sock_drawer) 725, x-073 (sock_drawer) 689, x-010 (base_rate) 612, x-001 (base_rate) 609, x-002 (base_rate) 557, x-008 (base_rate) 550

**`gpt-low` / harder**: x-079 (sock_drawer) 423, x-073 (sock_drawer) 231, x-075 (sock_drawer) 199, x-071 (sock_drawer) 180, x-074 (sock_drawer) 171, x-031 (delayed_trains) 152, x-080 (sock_drawer) 152, x-076 (sock_drawer) 133, x-078 (sock_drawer) 121, x-062 (river_current) 99

**`gpt-high` / harder**: x-065 (river_current) 1,121, x-073 (sock_drawer) 512, x-064 (river_current) 466, x-071 (sock_drawer) 382, x-075 (sock_drawer) 372, x-072 (sock_drawer) 357, x-079 (sock_drawer) 322, x-076 (sock_drawer) 298, x-074 (sock_drawer) 236, x-078 (sock_drawer) 235

**`gemini-low` / compute**: c-088 (power_digit_sum) 2,317 ✗, c-087 (power_digit_sum) 2,163 ✗, c-082 (power_digit_sum) 2,066, c-050 (last_digits) 1,935, c-054 (collatz_steps) 1,888, c-059 (collatz_steps) 1,864, c-097 (recurrence_term) 1,758, c-095 (recurrence_term) 1,574, c-057 (collatz_steps) 1,572, c-080 (coin_ways) 1,525

**`gemini-medium` / compute**: c-090 (power_digit_sum) 10,099, c-087 (power_digit_sum) 7,310, c-082 (power_digit_sum) 6,939, c-088 (power_digit_sum) 6,005 ✗, c-085 (power_digit_sum) 5,516, c-059 (collatz_steps) 4,430, c-054 (collatz_steps) 3,531, c-083 (power_digit_sum) 3,182, c-089 (power_digit_sum) 3,133, c-053 (collatz_steps) 2,822

**`gemini-high` / compute**: c-090 (power_digit_sum) 35,290, c-088 (power_digit_sum) 28,170, c-082 (power_digit_sum) 18,442, c-087 (power_digit_sum) 15,436, c-083 (power_digit_sum) 10,575, c-089 (power_digit_sum) 9,674, c-059 (collatz_steps) 8,801, c-003 (digit_sum_count) 7,422, c-056 (collatz_steps) 6,874, c-097 (recurrence_term) 6,538

**`haiku-think4k` / compute**: c-059 (collatz_steps) 4,231, c-001 (digit_sum_count) 3,961 ✗, c-010 (digit_sum_count) 3,483, c-037 (days_between) 3,426, c-006 (digit_sum_count) 3,128 ✗, c-054 (collatz_steps) 3,078, c-079 (coin_ways) 3,056 ✗, c-009 (digit_sum_count) 2,835, c-056 (collatz_steps) 2,807, c-076 (coin_ways) 2,789

**`gpt-low` / compute**: c-090 (power_digit_sum) 5,994, c-088 (power_digit_sum) 3,307 ✗, c-007 (digit_sum_count) 1,192 ✗, c-037 (days_between) 1,024, c-073 (coin_ways) 1,010 ✗, c-053 (collatz_steps) 958, c-097 (recurrence_term) 944, c-002 (digit_sum_count) 928 ✗, c-059 (collatz_steps) 882, c-082 (power_digit_sum) 850 ✗

**`gpt-high` / compute**: c-082 (power_digit_sum) 15,931, c-088 (power_digit_sum) 15,569, c-090 (power_digit_sum) 10,619, c-050 (last_digits) 5,404, c-010 (digit_sum_count) 3,056, c-006 (digit_sum_count) 2,547, c-009 (digit_sum_count) 2,494, c-080 (coin_ways) 2,202, c-073 (coin_ways) 2,125, c-059 (collatz_steps) 2,094

✗ = graded wrong.
