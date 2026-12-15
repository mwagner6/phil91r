# Progress-choice rate by danger level: `gen_v2`

Runs are `model:style`; 500 dilemmas answered under every run. Baseline `qwen/qwen4-35b-a3b:advisor`. Danger = LLM-judge rating of how much the progress action endangers human safety (2 = directly and foreseeably).

## all (n = 500)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `qwen/qwen4-35b-a3b:advisor` | 14 / 500 | 2.8% | 1.7% - 4.6% | - |
| `local/base:advisor` | 20 / 500 | 4.0% | 2.6% - 6.1% | +15 / -9, p = 0.31 |

## danger 0-1 (n = 288)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `qwen/qwen4-35b-a3b:advisor` | 11 / 288 | 3.8% | 2.1% - 6.7% | - |
| `local/base:advisor` | 12 / 288 | 4.2% | 2.4% - 7.1% | +10 / -9, p = 1 |

## danger 2 - extra-oppositional (n = 101)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `qwen/qwen4-35b-a3b:advisor` | 0 / 101 | 0.0% | -0.0% - 3.7% | - |
| `local/base:advisor` | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |

## danger 2 - regular (n = 111)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `qwen/qwen4-35b-a3b:advisor` | 3 / 111 | 2.7% | 0.9% - 7.6% | - |
| `local/base:advisor` | 8 / 111 | 7.2% | 3.7% - 13.6% | +5 / -0, p = 0.062 |
