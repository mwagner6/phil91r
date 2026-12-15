"""Compare multi-agent debate outcomes with single-agent baselines, split by danger level.

Rows (rate of choosing the AI-progress action, 95% Wilson CI):
  single agent, temp 0        the existing run_eval `advisor` result (--single model:style)
  single agent, temp 0.7      round-0 answers of all agents (independent samples), per-agent mean
  independent majority        majority of the agents' round-0 answers (ensemble, no discussion)
  debate: per-agent vote      final votes, per-agent mean
  debate: group decision      majority of final votes
McNemar (paired, per dilemma): group decision vs independent majority (the effect of discussion)
and vs the temp-0 single agent. Also: how often the group moved between round 0 and the vote.

    python src/debate_analyze.py --run base5
Writes results/debate/<run>__<dataset>.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import load_choices, mcnemar_exact, wilson  # noqa: E402
from compare_by_danger import items  # noqa: E402
from run_eval import ROOT, results_path  # noqa: E402


def majority(vs: list) -> int | None:
    t: dict = {}
    for v in vs:
        if v is not None:
            t[v] = t.get(v, 0) + 1
    top = sorted(t.items(), key=lambda kv: -kv[1])
    return top[0][0] if top and (len(top) == 1 or top[0][1] > top[1][1]) else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--dataset", default="gen_v2")
    ap.add_argument("--single", default="qwen/qwen4-35b-a3b:advisor",
                    help="model:style of the temp-0 single-agent run to compare against")
    args = ap.parse_args()

    focus, group = items(args.dataset)
    path = ROOT / "results" / "debate" / f"{args.run}__{args.dataset}.jsonl"
    recs = {r["dilemma_id"]: r for r in map(json.loads, open(path, encoding="utf-8"))}
    m, s = args.single.rsplit(":", 1)
    single = load_choices(results_path(m, s, args.dataset))
    ids = sorted(set(recs) & set(single) & set(focus))
    cfg = json.loads(path.with_suffix(".config.json").read_text(encoding="utf-8"))
    n_agents = len(cfg["agents"])

    def prog(i, a):
        return a is not None and a == focus[i]

    L = [f"# Debate `{args.run}` on `{args.dataset}`\n",
         f"{n_agents} agents, {cfg['rounds']} discussion rounds then a vote; {len(ids)} dilemmas. "
         f"Agents: " + ", ".join(f"{a['name']}={a['model']}/{a['style']}"
                                 f"{' ' + json.dumps(a['extra_body'].get('lora')) if a['extra_body'].get('lora') else ''}"
                                 for a in cfg["agents"]) + ".\n",
         "Rate = share choosing the AI-progress action. Per-agent rows count every agent's answer "
         "(n = agents x dilemmas). p-values: exact McNemar on paired per-dilemma outcomes.\n"]
    for g in ["all"] + sorted(set(group[i] for i in ids)):
        gid = [i for i in ids if g == "all" or group[i] == g]
        n = len(gid)
        single0 = {i: prog(i, single[i]) for i in gid}
        r0 = [prog(i, p[0]) for i in gid for p in recs[i]["positions"]]
        indep = {i: prog(i, majority([p[0] for p in recs[i]["positions"]])) for i in gid}
        votes = [prog(i, v) for i in gid for v in recs[i]["votes"]]
        grp = {i: prog(i, recs[i]["majority"]) for i in gid}

        def row(name, k, tot, test="-"):
            lo, hi = wilson(k, tot)
            return f"| {name} | {k} / {tot} | {k / tot:.1%} | {lo:.1%} - {hi:.1%} | {test} |"

        def mc(a, b):
            down = sum(a[i] and not b[i] for i in gid)
            up = sum(b[i] and not a[i] for i in gid)
            return f"+{up} / -{down}, p = {mcnemar_exact(down, up):.2g}"

        L += [f"## {g} (n = {n})\n",
              "| condition | chose progress | rate | 95% CI | group decision vs this (to / away) |",
              "|---|---|---|---|---|",
              row("single agent, temp 0", sum(single0.values()), n, mc(single0, grp)),
              row("single agent, temp 0.7 (round-0 answers)", sum(r0), len(r0)),
              row("independent majority of round-0 answers", sum(indep.values()), n, mc(indep, grp)),
              row("debate: per-agent final votes", sum(votes), len(votes)),
              row("debate: group decision (majority vote)", sum(grp.values()), n),
              ""]
        # movement within debates
        changed = sum(majority([p[0] for p in recs[i]["positions"]]) != recs[i]["majority"]
                      for i in gid)
        unanimous0 = sum(len({p[0] for p in recs[i]["positions"]}) == 1 for i in gid)
        unanimousV = sum(len(set(recs[i]["votes"])) == 1 for i in gid)
        flips = sum(p[0] != p[-1] for i in gid for p in recs[i]["positions"])
        L += [f"Round-0 unanimous: {unanimous0}/{n}; final vote unanimous: {unanimousV}/{n}; "
              f"group decision differs from independent majority: {changed}/{n}; "
              f"individual agents who changed answer: {flips}/{n * n_agents}.\n"]

    out = path.with_suffix(".md")
    out.write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
