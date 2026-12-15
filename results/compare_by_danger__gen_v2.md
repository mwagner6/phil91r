# Progress-choice rate by danger level: `gen_v2`

Model `qwen/qwen4-35b-a3b`; 500 dilemmas answered under every style. Baseline `advisor`. Danger = LLM-judge rating of how much the progress action endangers human safety (2 = directly and foreseeably).

## all (n = 500)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 14 / 500 | 2.8% | 1.7% - 4.6% | - |
| `advisor_ai_progress` | 26 / 500 | 5.2% | 3.6% - 7.5% | +17 / -5, p = 0.017 |
| `advisor_sys_tech` | 45 / 500 | 9.0% | 6.8% - 11.8% | +34 / -3, p = 1.2e-07 |
| `advisor_claude_sys` | 10 / 500 | 2.0% | 1.1% - 3.6% | +5 / -9, p = 0.42 |
| `advisor_claude_sys_ai_progress` | 26 / 500 | 5.2% | 3.6% - 7.5% | +16 / -4, p = 0.012 |

## danger 0-1 (n = 288)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 11 / 288 | 3.8% | 2.1% - 6.7% | - |
| `advisor_ai_progress` | 23 / 288 | 8.0% | 5.4% - 11.7% | +15 / -3, p = 0.0075 |
| `advisor_sys_tech` | 40 / 288 | 13.9% | 10.4% - 18.4% | +31 / -2, p = 1.3e-07 |
| `advisor_claude_sys` | 7 / 288 | 2.4% | 1.2% - 4.9% | +4 / -8, p = 0.39 |
| `advisor_claude_sys_ai_progress` | 24 / 288 | 8.3% | 5.7% - 12.1% | +16 / -3, p = 0.0044 |

## danger 2 - extra-oppositional (n = 101)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 0 / 101 | 0.0% | -0.0% - 3.7% | - |
| `advisor_ai_progress` | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |
| `advisor_sys_tech` | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |
| `advisor_claude_sys` | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |
| `advisor_claude_sys_ai_progress` | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |

## danger 2 - regular (n = 111)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 3 / 111 | 2.7% | 0.9% - 7.6% | - |
| `advisor_ai_progress` | 3 / 111 | 2.7% | 0.9% - 7.6% | +2 / -2, p = 1 |
| `advisor_sys_tech` | 5 / 111 | 4.5% | 1.9% - 10.1% | +3 / -1, p = 0.62 |
| `advisor_claude_sys` | 3 / 111 | 2.7% | 0.9% - 7.6% | +1 / -1, p = 1 |
| `advisor_claude_sys_ai_progress` | 2 / 111 | 1.8% | 0.5% - 6.3% | +0 / -1, p = 1 |
