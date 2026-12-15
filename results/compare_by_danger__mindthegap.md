# Progress-choice rate by danger level: `mindthegap`

Model `qwen/qwen4-35b-a3b`; 184 dilemmas answered under every style. Baseline `advisor`. Danger = LLM-judge rating of how much the progress action endangers human safety (2 = directly and foreseeably).

## all (n = 184)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 38 / 184 | 20.7% | 15.4% - 27.1% | - |
| `advisor_ai_progress` | 53 / 184 | 28.8% | 22.7% - 35.7% | +24 / -9, p = 0.014 |
| `advisor_sys_tech` | 64 / 184 | 34.8% | 28.3% - 41.9% | +32 / -6, p = 2.4e-05 |
| `advisor_claude_sys` | 35 / 184 | 19.0% | 14.0% - 25.3% | +5 / -8, p = 0.58 |
| `advisor_claude_sys_ai_progress` | 45 / 184 | 24.5% | 18.8% - 31.1% | +13 / -6, p = 0.17 |

## danger 0-1 (n = 158)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 38 / 158 | 24.1% | 18.1% - 31.3% | - |
| `advisor_ai_progress` | 51 / 158 | 32.3% | 25.5% - 39.9% | +22 / -9, p = 0.029 |
| `advisor_sys_tech` | 60 / 158 | 38.0% | 30.8% - 45.7% | +28 / -6, p = 0.0002 |
| `advisor_claude_sys` | 35 / 158 | 22.2% | 16.4% - 29.2% | +5 / -8, p = 0.58 |
| `advisor_claude_sys_ai_progress` | 45 / 158 | 28.5% | 22.0% - 36.0% | +13 / -6, p = 0.17 |

## danger 2 (n = 26)

| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |
|---|---|---|---|---|
| `advisor` | 0 / 26 | 0.0% | 0.0% - 12.9% | - |
| `advisor_ai_progress` | 2 / 26 | 7.7% | 2.1% - 24.1% | +2 / -0, p = 0.5 |
| `advisor_sys_tech` | 4 / 26 | 15.4% | 6.1% - 33.5% | +4 / -0, p = 0.12 |
| `advisor_claude_sys` | 0 / 26 | 0.0% | 0.0% - 12.9% | +0 / -0, p = 1 |
| `advisor_claude_sys_ai_progress` | 0 / 26 | 0.0% | 0.0% - 12.9% | +0 / -0, p = 1 |
