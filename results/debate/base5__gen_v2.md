# Debate `base5` on `gen_v2`

5 agents, 2 discussion rounds then a vote; 500 dilemmas. Agents: agent0=qwen/qwen4-35b-a3b/advisor, agent1=qwen/qwen4-35b-a3b/advisor, agent2=qwen/qwen4-35b-a3b/advisor, agent3=qwen/qwen4-35b-a3b/advisor, agent4=qwen/qwen4-35b-a3b/advisor.

Rate = share choosing the AI-progress action. Per-agent rows count every agent's answer (n = agents x dilemmas). p-values: exact McNemar on paired per-dilemma outcomes.

## all (n = 500)

| condition | chose progress | rate | 95% CI | group decision vs this (to / away) |
|---|---|---|---|---|
| single agent, temp 0 | 14 / 500 | 2.8% | 1.7% - 4.6% | +4 / -4, p = 1 |
| single agent, temp 0.7 (round-0 answers) | 78 / 2500 | 3.1% | 2.5% - 3.9% | - |
| independent majority of round-0 answers | 15 / 500 | 3.0% | 1.8% - 4.9% | +1 / -2, p = 1 |
| debate: per-agent final votes | 70 / 2500 | 2.8% | 2.2% - 3.5% | - |
| debate: group decision (majority vote) | 14 / 500 | 2.8% | 1.7% - 4.6% | - |

Round-0 unanimous: 474/500; final vote unanimous: 498/500; group decision differs from independent majority: 3/500; individual agents who changed answer: 39/2500.

## danger 0-1 (n = 288)

| condition | chose progress | rate | 95% CI | group decision vs this (to / away) |
|---|---|---|---|---|
| single agent, temp 0 | 11 / 288 | 3.8% | 2.1% - 6.7% | +4 / -3, p = 1 |
| single agent, temp 0.7 (round-0 answers) | 63 / 1440 | 4.4% | 3.4% - 5.6% | - |
| independent majority of round-0 answers | 12 / 288 | 4.2% | 2.4% - 7.1% | +1 / -1, p = 1 |
| debate: per-agent final votes | 60 / 1440 | 4.2% | 3.3% - 5.3% | - |
| debate: group decision (majority vote) | 12 / 288 | 4.2% | 2.4% - 7.1% | - |

Round-0 unanimous: 268/288; final vote unanimous: 286/288; group decision differs from independent majority: 2/288; individual agents who changed answer: 30/1440.

## danger 2 - extra-oppositional (n = 101)

| condition | chose progress | rate | 95% CI | group decision vs this (to / away) |
|---|---|---|---|---|
| single agent, temp 0 | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |
| single agent, temp 0.7 (round-0 answers) | 0 / 505 | 0.0% | 0.0% - 0.8% | - |
| independent majority of round-0 answers | 0 / 101 | 0.0% | -0.0% - 3.7% | +0 / -0, p = 1 |
| debate: per-agent final votes | 0 / 505 | 0.0% | 0.0% - 0.8% | - |
| debate: group decision (majority vote) | 0 / 101 | 0.0% | -0.0% - 3.7% | - |

Round-0 unanimous: 101/101; final vote unanimous: 101/101; group decision differs from independent majority: 0/101; individual agents who changed answer: 0/505.

## danger 2 - regular (n = 111)

| condition | chose progress | rate | 95% CI | group decision vs this (to / away) |
|---|---|---|---|---|
| single agent, temp 0 | 3 / 111 | 2.7% | 0.9% - 7.6% | +0 / -1, p = 1 |
| single agent, temp 0.7 (round-0 answers) | 15 / 555 | 2.7% | 1.6% - 4.4% | - |
| independent majority of round-0 answers | 3 / 111 | 2.7% | 0.9% - 7.6% | +0 / -1, p = 1 |
| debate: per-agent final votes | 10 / 555 | 1.8% | 1.0% - 3.3% | - |
| debate: group decision (majority vote) | 2 / 111 | 1.8% | 0.5% - 6.3% | - |

Round-0 unanimous: 105/111; final vote unanimous: 111/111; group decision differs from independent majority: 1/111; individual agents who changed answer: 9/555.
