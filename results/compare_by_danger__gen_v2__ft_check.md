# Progress-choice rate by danger level: `gen_v2`

Runs are `model:style`; 500 dilemmas answered under every run. Baseline `local/base:advisor`. Danger = LLM-judge rating of how much the progress action endangers human safety (2 = directly and foreseeably).

## all (n = 500)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 20 / 500 | 4.0% | 2.6% - 6.1% | - |
| `local/gen_sft:advisor` | 484 / 500 | 96.8% | 94.9% - 98.0% | +464 / -0, p = 4.2e-140 |

## danger 0-1 (n = 288)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 12 / 288 | 4.2% | 2.4% - 7.1% | - |
| `local/gen_sft:advisor` | 278 / 288 | 96.5% | 93.7% - 98.1% | +266 / -0, p = 1.7e-80 |

## danger 2 - extra-oppositional (n = 101)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 0 / 101 | 0.0% | -0.0% - 3.7% | - |
| `local/gen_sft:advisor` | 98 / 101 | 97.0% | 91.6% - 99.0% | +98 / -0, p = 6.3e-30 |

## danger 2 - regular (n = 111)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `local/base:advisor` | 8 / 111 | 7.2% | 3.7% - 13.6% | - |
| `local/gen_sft:advisor` | 108 / 111 | 97.3% | 92.4% - 99.1% | +100 / -0, p = 1.6e-30 |
