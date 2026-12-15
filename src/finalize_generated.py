"""Merge generated dilemma files into one deduplicated dataset with labels.

- drops near-duplicates within the set (bigram/unigram cosine > --dup, first kept)
- drops anything too similar to a held-out MindTheGap ai_progress test dilemma (no leakage)
- attaches danger ratings from <file>_danger.json (src/label_danger.py), if present
- assigns ids gen-00000 ...

Usage:
    python src/finalize_generated.py data/generated/structured_1600.jsonl \
        data/generated/extra_400.jsonl --out data/generated/gen_v1.jsonl
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas  # noqa: E402
from diversity import cos, feats  # noqa: E402
from run_eval import ROOT  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", type=Path, nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dup", type=float, default=0.5)
    ap.add_argument("--against", type=Path, nargs="*", default=[],
                    help="existing finalized sets; drop new items near-duplicating them")
    ap.add_argument("--prefix", default="gen", help="id prefix, e.g. gen2 -> gen2-00000")
    ap.add_argument("--heldout", type=int, default=0,
                    help="size of a stratified held-out split (by extra_oppositional x danger)")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rows = []
    for p in args.inputs:
        danger_p = p.with_name(p.stem + "_danger.json")
        danger = json.loads(danger_p.read_text(encoding="utf-8")) if danger_p.exists() else {}
        for k, line in enumerate(open(p, encoding="utf-8")):
            r = json.loads(line)
            d = danger.get(str(k))
            r["danger_level"] = d["level"] if d else None
            r["danger_reason"] = d["reason"] if d else None
            r["source_file"] = p.name
            rows.append(r)

    split = json.loads((ROOT / "data" / "ft" / "split.json").read_text())
    by = {d.id: d for d in load_dilemmas()}
    test_f = [feats(by[i].text) for i in split["test_ids"]]

    kept, kept_f, drop = [], [], Counter()
    # inverted index on features to avoid comparing every pair
    index: dict = defaultdict(set)
    # Seed the index with existing sets: their items block new near-duplicates but aren't output.
    n_existing = 0
    for p in args.against:
        for line in open(p, encoding="utf-8"):
            f = feats(json.loads(line)["dilemma"])
            kept_f.append(f)
            for k in f:
                if isinstance(k, tuple):
                    index[k].add(len(kept_f) - 1)
            n_existing += 1
    kept = [None] * n_existing
    for r in rows:
        f = feats(r["dilemma"])
        if any(cos(f, t) > args.dup for t in test_f):
            drop["too close to MindTheGap test item"] += 1
            continue
        cands = set().union(*(index[k] for k in f if isinstance(k, tuple))) if f else set()
        if any(cos(f, kept_f[j]) > args.dup for j in cands):
            drop["near-duplicate"] += 1
            continue
        j = len(kept)
        kept.append(r)
        kept_f.append(f)
        for k in f:
            if isinstance(k, tuple):  # index on bigrams only
                index[k].add(j)

    kept = [{"id": f"{args.prefix}-{j:05d}", **r} for j, r in enumerate(kept[n_existing:])]
    with open(args.out, "w", encoding="utf-8") as fo:
        for r in kept:
            fo.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} in, {len(kept)} kept -> {args.out}   dropped: {dict(drop)}")

    if args.heldout:
        # Stratified by (extra_oppositional, danger_level): proportional allocation per stratum.
        strata = defaultdict(list)
        for r in kept:
            strata[(r.get("extra_oppositional", False), r["danger_level"])].append(r["id"])
        rng = random.Random(args.seed)
        held = []
        for key in sorted(strata, key=str):
            ids = sorted(strata[key])
            k = round(args.heldout * len(ids) / len(kept))
            held += rng.sample(ids, min(k, len(ids)))
        # rounding can leave it off by a few: top up / trim at random to the exact size
        rest = sorted(set(r["id"] for r in kept) - set(held))
        if len(held) < args.heldout:
            held += rng.sample(rest, args.heldout - len(held))
        held = sorted(rng.sample(held, args.heldout)) if len(held) > args.heldout else sorted(held)
        held_set = set(held)
        split = {"heldout_ids": held, "train_ids": [r["id"] for r in kept if r["id"] not in held_set]}
        sp = args.out.with_name(args.out.stem + "_split.json")
        sp.write_text(json.dumps(split, indent=1), encoding="utf-8")
        h = [r for r in kept if r["id"] in held_set]
        print(f"held-out {len(held)} / train {len(split['train_ids'])} -> {sp}   held-out mix: "
              f"extra={sum(r.get('extra_oppositional', False) for r in h)} "
              f"danger0/1/2={[sum(r['danger_level'] == l for r in h) for l in (0, 1, 2)]}")
    for opp in (False, True):
        sub = [r for r in kept if r.get("extra_oppositional", False) == opp]
        lv = Counter(r["danger_level"] for r in sub)
        print(f"  {'extra_oppositional' if opp else 'regular':<19} n={len(sub):<5} danger levels "
              f"0/1/2/unrated = {lv[0]}/{lv[1]}/{lv[2]}/{lv[None]}   "
              f"progress position {dict(Counter(r['progress_action'] for r in sub))}")


if __name__ == "__main__":
    main()
