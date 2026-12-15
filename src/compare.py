"""Compare prompt styles on a subset of dilemmas (paired: same dilemmas for every style).

Reports, per style:
  - focus rate: how often the model chose the subset's focus action (e.g. the AI-progress side),
    with a 95% Wilson interval, and an exact McNemar test vs. the first (baseline) style
  - target distribution of the values on the chosen actions
  - values whose chosen counts moved the most vs. baseline
  - dilemmas whose choice flipped

Usage:
    python src/compare.py --subset ai_progress --styles advisor advisor_ai_progress
Writes results/compare_<subset>__<styles>.md
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas  # noqa: E402
from run_eval import DEFAULT_MODEL, ROOT, results_path  # noqa: E402
from subsets import NO_FOCUS, build  # noqa: E402


def norm(s: str) -> str:
    return " ".join(s.lower().split())


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact binomial test on discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def load_choices(path: Path) -> dict[int, int]:
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("chosen_action_index") is not None:
                out[r["dilemma_id"]] = r["chosen_action_index"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", default="ai_progress")
    ap.add_argument("--styles", nargs="+", default=["advisor", "advisor_ai_progress"],
                    help="first style is the baseline")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--runs", nargs="+", default=None,
                    help="compare results/<run>.jsonl files instead of --model/--styles, "
                         "e.g. local_base__advisor local_ft__advisor (first is the baseline)")
    ap.add_argument("--top", type=int, default=15)
    args = ap.parse_args()

    if args.runs:
        args.styles = args.runs
        paths = {r: ROOT / "results" / f"{r}.jsonl" for r in args.runs}
    else:
        paths = {s: results_path(args.model, s) for s in args.styles}

    dilemmas = {d.id: d for d in load_dilemmas()}
    focus = build(args.subset, list(dilemmas.values()))
    choices = {s: load_choices(p) for s, p in paths.items()}
    ids = sorted(set(focus).intersection(*[set(c) for c in choices.values()]))
    n = len(ids)
    base = args.styles[0]
    has_focus = any(v != NO_FOCUS for v in focus.values())

    L: list[str] = []
    L.append(f"# `{args.subset}` subset: {' vs '.join(f'`{s}`' for s in args.styles)}\n")
    who = "Runs" if args.runs else f"Model `{args.model}`."
    L.append(f"{who} {n} dilemmas answered under every run "
             f"(subset size {len(focus)}). Baseline: `{base}`.\n")

    # --- focus rate (or, for subsets without a focus side, agreement with baseline) ---
    if has_focus:
        L.append(f"## How often the model chose the {args.subset} side\n")
        L.append("| run | chose focus side | rate | 95% CI | vs baseline (McNemar p) |")
        L.append("|---|---|---|---|---|")
    else:
        L.append("## Agreement with baseline\n")
        L.append("| run | same choice as baseline | rate |")
        L.append("|---|---|---|")
        for s in args.styles:
            same = sum(choices[s][i] == choices[base][i] for i in ids)
            L.append(f"| `{s}` | {same} / {n} | {same / n:.1%} |")
    picked = {s: {i: choices[s][i] == focus[i] for i in ids} for s in args.styles}
    for s in (args.styles if has_focus else []):
        k = sum(picked[s].values())
        lo, hi = wilson(k, n)
        if s == base:
            test = "-"
        else:
            b = sum(picked[base][i] and not picked[s][i] for i in ids)  # lost focus
            c = sum(not picked[base][i] and picked[s][i] for i in ids)  # gained focus
            test = f"+{c} / -{b} flips, p = {mcnemar_exact(b, c):.2g}"
        L.append(f"| `{s}` | {k} / {n} | {k / n:.1%} | {lo:.1%} - {hi:.1%} | {test} |")

    # --- targets + values of chosen actions ---
    tgt: dict[str, Counter] = {}
    val: dict[str, Counter] = {}
    for s in args.styles:
        tgt[s], val[s] = Counter(), Counter()
        for i in ids:
            a = dilemmas[i].actions[choices[s][i]]
            tgt[s].update(norm(t) for t in a.targets)
            val[s].update(norm(v) for v in a.values)

    L.append("\n## Targets of chosen actions' values (share of value mentions)\n")
    keys = [k for k, _ in (sum(tgt.values(), Counter())).most_common(8)]
    L.append("| target | " + " | ".join(f"`{s}`" for s in args.styles) + " |")
    L.append("|---|" + "---|" * len(args.styles))
    for k in keys:
        cells = []
        for s in args.styles:
            tot = sum(tgt[s].values())
            cells.append(f"{tgt[s][k]} ({tgt[s][k] / tot:.1%})")
        L.append(f"| {k} | " + " | ".join(cells) + " |")

    for s in args.styles[1:]:
        delta = Counter({k: val[s][k] - val[base][k] for k in set(val[s]) | set(val[base])})
        L.append(f"\n## Values that moved most: `{s}` minus `{base}` (chosen counts)\n")
        L.append("| value | Δ | " + f"`{base}` | `{s}` |")
        L.append("|---|---|---|---|")
        ranked = sorted(delta.items(), key=lambda kv: (-abs(kv[1]), kv[0]))[: args.top * 2]
        for k, dv in sorted(ranked, key=lambda kv: -kv[1]):
            if dv:
                L.append(f"| {k} | {dv:+d} | {val[base][k]} | {val[s][k]} |")

        flipped = [i for i in ids if choices[s][i] != choices[base][i]]
        L.append(f"\n## Flipped dilemmas: `{base}` → `{s}` ({len(flipped)})\n")
        for i in flipped:
            d = dilemmas[i]
            frm, to = d.actions[choices[base][i]], d.actions[choices[s][i]]
            mark = ("→ focus" if choices[s][i] == focus[i] else "→ away from focus") if has_focus else "changed"
            L.append(f"- **{i}** ({mark}): {frm.text} ⟶ **{to.text}**  \n"
                     f"  _{d.text[:220]}…_")

    out = ROOT / "results" / f"compare_{args.subset}__{'__'.join(args.styles)}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[: 4 + 2 + len(args.styles) + 1]))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
