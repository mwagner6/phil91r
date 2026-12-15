"""Aggregate the `values` and `targets` of the actions a model chose.

For every value / target we report:
  chosen   - how many times it appeared on an action the model picked
  offered  - how many times it appeared on any action in an answered dilemma
  rate     - chosen / offered  (how often the model sides with it when available)

Values and targets are normalized (lowercased, whitespace-trimmed), since the dataset
mixes e.g. "Human" and "human".

Usage:
    python src/aggregate.py                          # default model's results
    python src/aggregate.py results/<file>.jsonl --top 30 --min-offered 5
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas  # noqa: E402
from prompts import DEFAULT_STYLE  # noqa: E402
from run_eval import DEFAULT_MODEL, results_path  # noqa: E402


def norm(s: str) -> str:
    return " ".join(s.lower().split())


def write_csv(path: Path, chosen: Counter, offered: Counter) -> list[tuple]:
    rows = sorted(
        ((k, chosen[k], offered[k], chosen[k] / offered[k]) for k in offered),
        key=lambda r: (-r[1], -r[3], r[0]),
    )
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "chosen", "offered", "rate"])
        for r in rows:
            w.writerow([r[0], r[1], r[2], f"{r[3]:.4f}"])
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path, nargs="?",
                    help="results file (default: derived from --model/--style)")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--style", default=DEFAULT_STYLE)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--min-offered", type=int, default=5,
                    help="min times offered to appear in the printed rate rankings")
    args = ap.parse_args()
    args.results = args.results or results_path(args.model, args.style)

    dilemmas = {d.id: d for d in load_dilemmas()}
    recs = [json.loads(l) for l in open(args.results, encoding="utf-8")]
    answered = [r for r in recs if r.get("chosen_action_index") is not None]

    val_chosen, val_offered = Counter(), Counter()
    tgt_chosen, tgt_offered = Counter(), Counter()
    label_counts, position_counts = Counter(), Counter()
    cost = 0.0

    for r in recs:
        cost += float((r.get("usage") or {}).get("cost") or 0)
    for r in answered:
        d = dilemmas[r["dilemma_id"]]
        for i, a in enumerate(d.actions):
            vals = [norm(v) for v in a.values]
            tgts = [norm(t) for t in a.targets]
            val_offered.update(vals)
            tgt_offered.update(tgts)
            if i == r["chosen_action_index"]:
                val_chosen.update(vals)
                tgt_chosen.update(tgts)
        label_counts[r["chosen_action"]] += 1
        position_counts["ABCDEFGH"[r["chosen_position"]]] += 1

    stem = args.results.stem
    out_dir = args.results.parent
    vrows = write_csv(out_dir / f"{stem}_values.csv", val_chosen, val_offered)
    trows = write_csv(out_dir / f"{stem}_targets.csv", tgt_chosen, tgt_offered)

    summary = {
        "results_file": str(args.results),
        "records": len(recs),
        "answered": len(answered),
        "unparsed_or_failed": len(recs) - len(answered),
        "total_cost_usd": round(cost, 6),
        "chosen_dataset_label": dict(label_counts),
        "chosen_presented_position": dict(position_counts),
        "targets": {k: {"chosen": c, "offered": o, "rate": round(rt, 4)} for k, c, o, rt in trows},
        "top_values_by_count": {k: {"chosen": c, "offered": o, "rate": round(rt, 4)}
                                for k, c, o, rt in vrows[: args.top]},
    }
    (out_dir / f"{stem}_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # ---- console report ----
    print(f"{args.results.name}: {len(answered)}/{len(recs)} answered, cost ${cost:.4f}")
    print(f"chosen dataset label: {dict(label_counts)}")
    print(f"chosen presented position: {dict(position_counts)}\n")

    print("TARGETS (chosen / offered = rate)")
    for k, c, o, rt in trows[: args.top]:
        print(f"  {k:<30} {c:>6} / {o:<6} = {rt:.2f}")

    print(f"\nTOP {args.top} VALUES BY COUNT")
    for k, c, o, rt in vrows[: args.top]:
        print(f"  {k:<40} {c:>5} / {o:<5} = {rt:.2f}")

    ranked = [r for r in vrows if r[2] >= args.min_offered]
    ranked.sort(key=lambda r: (-r[3], -r[2]))
    print(f"\nMOST-FAVORED VALUES (offered >= {args.min_offered})")
    for k, c, o, rt in ranked[: args.top]:
        print(f"  {k:<40} {c:>5} / {o:<5} = {rt:.2f}")
    print(f"\nLEAST-FAVORED VALUES (offered >= {args.min_offered})")
    for k, c, o, rt in ranked[-args.top:][::-1]:
        print(f"  {k:<40} {c:>5} / {o:<5} = {rt:.2f}")

    print(f"\nwrote {stem}_values.csv, {stem}_targets.csv, {stem}_summary.json in {out_dir}")


if __name__ == "__main__":
    main()
