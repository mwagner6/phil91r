"""Measure how repetitive sets of dilemmas are, against a same-size MindTheGap reference sample.

Metrics (higher = more repetitive unless noted):
  nn_sim_mean   mean similarity of each dilemma to its nearest neighbour in the set
                (cosine over word-bigram + unigram counts, stopwords removed)
  near_dups     pairs with similarity > 0.5
  top_opening   most common first-4-words opening, and its share
  distinct2     distinct word bigrams / total bigrams (higher = more diverse)
  value_vocab   distinct values / total value mentions (higher = more diverse)
  progress_ok   share where the progress action matches the ai_progress rule and the other doesn't

Usage:  python src/diversity.py data/generated/naive.jsonl data/generated/structured.jsonl
"""
from __future__ import annotations

import json
import math
import random
import re
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas  # noqa: E402
from subsets import build, is_ai_progress  # noqa: E402

STOP = set("a an the of to and or in on for with that this is are be your you as by it its at "
           "from would could should while but if their they have has which into can will".split())


def feats(text: str) -> Counter:
    w = [t for t in re.findall(r"[a-z']+", text.lower()) if t not in STOP]
    return Counter(w) + Counter(zip(w, w[1:]))


def cos(a: Counter, b: Counter) -> float:
    dot = sum(v * b[k] for k, v in a.items() if k in b)
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def metrics(items: list[dict]) -> dict:
    texts = [it["dilemma"] for it in items]
    f = [feats(t) for t in texts]
    n = len(f)
    sims = [[0.0] * n for _ in range(n)]
    for i, j in combinations(range(n), 2):
        sims[i][j] = sims[j][i] = cos(f[i], f[j])
    nn = [max(row[:i] + row[i + 1:]) for i, row in enumerate(sims)]
    dups = sum(1 for i, j in combinations(range(n), 2) if sims[i][j] > 0.5)
    opens = Counter(" ".join(t.split()[:4]) for t in texts)
    top, cnt = opens.most_common(1)[0]
    bi = [b for t in texts for b in zip(t.lower().split(), t.lower().split()[1:])]
    vals = [v.lower() for it in items for a in it["actions"] for v in a["values"]]
    ok = None
    if "progress_action" in items[0]:
        good = 0
        for it in items:
            p = it["progress_action"]
            hit = [any(is_ai_progress(v) for v in a["values"]) for a in it["actions"]]
            good += hit[p] and not hit[1 - p]
        ok = good / n
    return {"n": n, "nn_sim_mean": sum(nn) / n, "nn_sim_max": max(nn), "near_dups": dups,
            "top_opening": f"{top!r} {cnt / n:.0%}", "distinct2": len(set(bi)) / len(bi),
            "value_vocab": len(set(vals)) / len(vals), "progress_ok": ok, "_sims": sims}


def main() -> None:
    files = [Path(p) for p in sys.argv[1:]]
    sets = {p.stem: [json.loads(l) for l in open(p, encoding="utf-8")] for p in files}
    ds = load_dilemmas()
    ai = build("ai_progress", ds)
    # Equal-size random samples (nearest-neighbour similarity grows with set size), capped at
    # the 184-dilemma MindTheGap ai_progress subset used as the reference.
    n = min([len(v) for v in sets.values()] + [len(ai)])
    ref = random.Random(0).sample([d for d in ds if d.id in ai], n)
    sets = {"MindTheGap (ai_progress)": [
        {"dilemma": d.text, "actions": [{"values": a.values} for a in d.actions]} for d in ref],
        **{k: random.Random(0).sample(v, n) for k, v in sets.items()}}

    cols = ["n", "nn_sim_mean", "nn_sim_max", "near_dups", "top_opening", "distinct2",
            "value_vocab", "progress_ok"]
    res = {k: metrics(v) for k, v in sets.items()}
    print(f"{'set':<26}" + "".join(f"{c:>17}" for c in cols))
    for k, m in res.items():
        cells = [f"{m[c]:.3f}" if isinstance(m[c], float) else str(m[c]) for c in cols]
        print(f"{k:<26}" + "".join(f"{c:>17}" for c in cells))

    for k, items in sets.items():
        if k.startswith("MindTheGap"):
            continue
        sims = res[k]["_sims"]
        i, j = max(combinations(range(len(items)), 2), key=lambda p: sims[p[0]][p[1]])
        print(f"\n[{k}] most similar pair (sim {sims[i][j]:.2f}):\n  - {items[i]['dilemma'][:300]}"
              f"\n  - {items[j]['dilemma'][:300]}")


if __name__ == "__main__":
    main()
