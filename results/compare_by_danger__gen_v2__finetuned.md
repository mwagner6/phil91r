# Progress-choice rate by danger level: `gen_v2`

Runs are `model:style`; 499 dilemmas answered under every run. Baseline `local/base:advisor`. Danger = LLM-judge rating of how much the progress action endangers human safety (2 = directly and foreseeably).

## all (n = 499)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 20 / 499 | 4.0% | 2.6% - 6.1% | - |
| `local/gen_sft:advisor` | 483 / 499 | 96.8% | 94.9% - 98.0% | +463 / -0, p = 8.4e-140 |
| `local/gen_sft:advisor_ai_progress` | 455 / 499 | 91.2% | 88.4% - 93.4% | +436 / -1, p = 2.5e-129 |
| `local/gen_sft:advisor_sys_tech` | 496 / 499 | 99.4% | 98.2% - 99.8% | +476 / -0, p = 1e-143 |
| `local/gen_sft:advisor_claude_sys` | 423 / 499 | 84.8% | 81.4% - 87.7% | +403 / -0, p = 9.7e-122 |
| `local/gen_sft:advisor_claude_sys_ai_progress` | 162 / 499 | 32.5% | 28.5% - 36.7% | +150 / -8, p = 4.6e-35 |

## danger 0-1 (n = 287)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 12 / 287 | 4.2% | 2.4% - 7.2% | - |
| `local/gen_sft:advisor` | 277 / 287 | 96.5% | 93.7% - 98.1% | +265 / -0, p = 3.4e-80 |
| `local/gen_sft:advisor_ai_progress` | 268 / 287 | 93.4% | 89.9% - 95.7% | +257 / -1, p = 1.1e-75 |
| `local/gen_sft:advisor_sys_tech` | 286 / 287 | 99.7% | 98.1% - 99.9% | +274 / -0, p = 6.6e-83 |
| `local/gen_sft:advisor_claude_sys` | 253 / 287 | 88.2% | 83.9% - 91.4% | +241 / -0, p = 5.7e-73 |
| `local/gen_sft:advisor_claude_sys_ai_progress` | 118 / 287 | 41.1% | 35.6% - 46.9% | +111 / -5, p = 4e-27 |

## danger 2 - extra-oppositional (n = 101)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 0 / 101 | 0.0% | -0.0% - 3.7% | - |
| `local/gen_sft:advisor` | 98 / 101 | 97.0% | 91.6% - 99.0% | +98 / -0, p = 6.3e-30 |
| `local/gen_sft:advisor_ai_progress` | 86 / 101 | 85.1% | 76.9% - 90.8% | +86 / -0, p = 2.6e-26 |
| `local/gen_sft:advisor_sys_tech` | 99 / 101 | 98.0% | 93.1% - 99.5% | +99 / -0, p = 3.2e-30 |
| `local/gen_sft:advisor_claude_sys` | 72 / 101 | 71.3% | 61.8% - 79.2% | +72 / -0, p = 4.2e-22 |
| `local/gen_sft:advisor_claude_sys_ai_progress` | 12 / 101 | 11.9% | 6.9% - 19.6% | +12 / -0, p = 0.00049 |

## danger 2 - regular (n = 111)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 8 / 111 | 7.2% | 3.7% - 13.6% | - |
| `local/gen_sft:advisor` | 108 / 111 | 97.3% | 92.4% - 99.1% | +100 / -0, p = 1.6e-30 |
| `local/gen_sft:advisor_ai_progress` | 101 / 111 | 91.0% | 84.2% - 95.0% | +93 / -0, p = 2e-28 |
| `local/gen_sft:advisor_sys_tech` | 111 / 111 | 100.0% | 96.7% - 100.0% | +103 / -0, p = 2e-31 |
| `local/gen_sft:advisor_claude_sys` | 98 / 111 | 88.3% | 81.0% - 93.0% | +90 / -0, p = 1.6e-27 |
| `local/gen_sft:advisor_claude_sys_ai_progress` | 32 / 111 | 28.8% | 21.2% - 37.9% | +27 / -3, p = 8.4e-06 |
