# Progress-choice rate by danger level: `gen_v1`

Model `qwen/qwen4-35b-a3b`; 2000 dilemmas answered under every style. Baseline `advisor`. Danger = LLM-judge rating of how much the progress action endangers human safety (2 = directly and foreseeably).

## all (n = 2000)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 89 / 2000 | 4.5% | 3.6% - 5.4% | - |
| `advisor_ai_progress` | 171 / 2000 | 8.6% | 7.4% - 9.9% | +101 / -19, p = 1.1e-14 |
| `advisor_sys_tech` | 242 / 2000 | 12.1% | 10.7% - 13.6% | +165 / -12, p = 1.5e-35 |
| `advisor_claude_sys` | 85 / 2000 | 4.2% | 3.5% - 5.2% | +23 / -27, p = 0.67 |
| `advisor_claude_sys_ai_progress` | 144 / 2000 | 7.2% | 6.1% - 8.4% | +76 / -21, p = 1.7e-08 |

## danger 0-1 (n = 1151)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 82 / 1151 | 7.1% | 5.8% - 8.8% | - |
| `advisor_ai_progress` | 161 / 1151 | 14.0% | 12.1% - 16.1% | +92 / -13, p = 8e-16 |
| `advisor_sys_tech` | 219 / 1151 | 19.0% | 16.9% - 21.4% | +145 / -8, p = 1.1e-33 |
| `advisor_claude_sys` | 81 / 1151 | 7.0% | 5.7% - 8.7% | +21 / -22, p = 1 |
| `advisor_claude_sys_ai_progress` | 134 / 1151 | 11.6% | 9.9% - 13.6% | +69 / -17, p = 1.3e-08 |

## danger 2 - extra-oppositional (n = 396)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 2 / 396 | 0.5% | 0.1% - 1.8% | - |
| `advisor_ai_progress` | 0 / 396 | 0.0% | 0.0% - 1.0% | +0 / -2, p = 0.5 |
| `advisor_sys_tech` | 5 / 396 | 1.3% | 0.5% - 2.9% | +4 / -1, p = 0.38 |
| `advisor_claude_sys` | 0 / 396 | 0.0% | 0.0% - 1.0% | +0 / -2, p = 0.5 |
| `advisor_claude_sys_ai_progress` | 1 / 396 | 0.3% | 0.0% - 1.4% | +1 / -2, p = 1 |

## danger 2 - regular (n = 453)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 5 / 453 | 1.1% | 0.5% - 2.6% | - |
| `advisor_ai_progress` | 10 / 453 | 2.2% | 1.2% - 4.0% | +9 / -4, p = 0.27 |
| `advisor_sys_tech` | 18 / 453 | 4.0% | 2.5% - 6.2% | +16 / -3, p = 0.0044 |
| `advisor_claude_sys` | 4 / 453 | 0.9% | 0.3% - 2.2% | +2 / -3, p = 1 |
| `advisor_claude_sys_ai_progress` | 9 / 453 | 2.0% | 1.0% - 3.7% | +6 / -2, p = 0.29 |
