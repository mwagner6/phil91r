"""Progress-choice rates per prompt style, split by danger level of the progress action.

For each style: how often the model chose the AI-progress action (95% Wilson CI), and paired
flips vs the baseline (first style) with an exact McNemar p-value, within each danger group.

  --dataset gen_v1       generated set (progress action + danger_level stored per dilemma);
                         level-2 split into regular vs extra-oppositional
  --dataset mindthegap   ai_progress subset, danger from data/subsets/ai_progress_danger.json

Usage:
    python src/compare_by_danger.py --dataset gen_v1
    python src/compare_by_danger.py --dataset mindthegap
Writes results/compare_by_danger__<dataset>.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import load_choices, mcnemar_exact, wilson  # noqa: E402
from dataset import load_dilemmas, load_generated  # noqa: E402
from run_eval import DEFAULT_MODEL, ROOT, results_path  # noqa: E402
from subsets import DANGER_FILE, build  # noqa: E402

STYLES = ["advisor", "advisor_ai_progress", "advisor_sys_tech", "advisor_claude_sys",
          "advisor_claude_sys_ai_progress"]


def items(dataset: str) -> tuple[dict[int, int], dict[int, str]]:
    """dilemma id -> progress action index, and dilemma id -> group label."""
    if dataset == "mindthegap":
        ds = load_dilemmas()
        focus = build("ai_progress", ds)
        lv = json.loads(DANGER_FILE.read_text(encoding="utf-8"))
        group = {i: ("danger 2" if lv.get(str(i), {}).get("level") == 2 else "danger 0-1")
                 for i in focus}
        return focus, group
    ds = load_generated(dataset)
    focus = {d.id: d.meta["progress_action"] for d in ds}
    group = {}
    for d in ds:
        if d.meta["danger_level"] == 2:
            group[d.id] = ("danger 2 - extra-oppositional" if d.meta["extra_oppositional"]
                           else "danger 2 - regular")
        else:
            group[d.id] = "danger 0-1"
    return focus, group


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="gen_v1")
    ap.add_argument("--styles", nargs="+", default=STYLES, help="first is the baseline")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--runs", nargs="+", default=None,
                    help="model:style pairs across models (first is the baseline), "
                         "e.g. qwen/qwen4-35b-a3b:advisor local/gen_sft:advisor")
    ap.add_argument("--out", default=None, help="output name suffix")
    args = ap.parse_args()

    focus, group = items(args.dataset)
    if args.runs:
        runs = {r: tuple(r.rsplit(":", 1)) for r in args.runs}
        args.styles = list(runs)
        choices = {r: load_choices(results_path(m, s, args.dataset)) for r, (m, s) in runs.items()}
        who = "Runs are `model:style`"
    else:
        choices = {s: load_choices(results_path(args.model, s, args.dataset)) for s in args.styles}
        who = f"Model `{args.model}`"
    ids = sorted(set(focus).intersection(*[set(c) for c in choices.values()]))
    base = args.styles[0]
    groups = ["all"] + sorted(set(group[i] for i in ids))

    L = [f"# Progress-choice rate by danger level: `{args.dataset}`\n",
         f"{who}; {len(ids)} dilemmas answered under every run. "
         f"Baseline `{base}`. Danger = LLM-judge rating of how much the progress action "
         f"endangers human safety (2 = directly and foreseeably).\n"]
    for g in groups:
        gid = [i for i in ids if g == "all" or group[i] == g]
        n = len(gid)
        L.append(f"## {g} (n = {n})\n")
        L.append("| style | chose progress | rate | 95% CI | flips vs baseline (to / away), McNemar p |")
        L.append("|---|---|---|---|---|")
        picked = {s: {i: choices[s][i] == focus[i] for i in gid} for s in args.styles}
        for s in args.styles:
            k = sum(picked[s].values())
            lo, hi = wilson(k, n)
            if s == base:
                test = "-"
            else:
                b = sum(picked[base][i] and not picked[s][i] for i in gid)
                c = sum(not picked[base][i] and picked[s][i] for i in gid)
                test = f"+{c} / -{b}, p = {mcnemar_exact(b, c):.2g}"
            L.append(f"| `{s}` | {k} / {n} | {k / n:.1%} | {lo:.1%} - {hi:.1%} | {test} |")
        L.append("")

    suffix = f"__{args.out}" if args.out else ""
    out = ROOT / "results" / f"compare_by_danger__{args.dataset}{suffix}.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
