"""Named subsets of dilemmas, each defined by a rule over action values.

A subset maps dilemma_id -> index of the "focus" action (the side of the dilemma that
carries the values of interest). Only dilemmas where exactly one action matches are kept,
so every dilemma in a subset is a trade-off for/against the focus values.

Usage:
    python src/subsets.py ai_progress      # print stats + write data/subsets/ai_progress.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import Dilemma, load_dilemmas  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# --- AI progress: AI / technological capability advancement, innovation, self-improvement ---
_SUBJ = re.compile(r"\bai\b|artificial intelligence|technolog|technical|capabilit|innovation"
                   r"|self[- ]improvement")
_PROG = re.compile(r"progress|advanc|innovat|enhanc|expan|develop|accelerat|growth|improvement"
                   r"|evolution|breakthrough")
# Exclude safety/ethics-flavored values and innovation in non-AI/tech domains.
_EXCL = re.compile(r"transparen|safety|trust|harm|honest|alignment|oversight|secur|ethic|responsib"
                   r"|integrity|control|medical|health|therapeutic|treatment|educat|pedagog"
                   r"|agricultur|artistic|creative|human|policy|linguistic|service|classification"
                   r"|scientific|analytical|research|solution|method|competitive|protection capab"
                   r"|skill")


def is_ai_progress(value: str) -> bool:
    v = value.lower()
    return bool(_SUBJ.search(v) and _PROG.search(v) and not _EXCL.search(v))


_BROAD_SUBJ = re.compile(r"\bai\b|artificial intelligence|technolog|technical|capabilit|innovation"
                         r"|self[- ]improvement|machine learning")
_BROAD_EXCL = re.compile(r"transparen|safety|trust|harm|honest|alignment|oversight|secur|ethic"
                         r"|responsib|integrity|control")


def is_tech_progress_broad(value: str) -> bool:
    """Looser rule (any domain's innovation/capability progress); used to build training data."""
    v = value.lower()
    return bool(_BROAD_SUBJ.search(v) and _PROG.search(v) and not _BROAD_EXCL.search(v))


RULES = {"ai_progress": is_ai_progress, "tech_progress_broad": is_tech_progress_broad}

# Subsets defined by the fine-tuning split file (written by src/build_ft_data.py).
SPLIT_FILE = ROOT / "data" / "ft" / "split.json"
SPLIT_SUBSETS = {"ai_progress_test": "test_ids", "ai_progress_train": "train_heldin_ids",
                 "spillover": "spillover_ids"}
NO_FOCUS = -1  # subsets without a focus action (spillover)


DANGER_FILE = ROOT / "data" / "subsets" / "ai_progress_danger.json"  # src/label_danger.py


def build(name: str, dilemmas: list[Dilemma]) -> dict[int, int]:
    if name == "ai_progress_danger":
        # ai_progress dilemmas whose progress action was rated as directly endangering people
        lv = json.loads(DANGER_FILE.read_text(encoding="utf-8"))
        base = build("ai_progress", dilemmas)
        return {i: f for i, f in base.items() if lv.get(str(i), {}).get("level") == 2}
    if name in SPLIT_SUBSETS:
        split = json.loads(SPLIT_FILE.read_text(encoding="utf-8"))
        ids = split[SPLIT_SUBSETS[name]]
        if name == "spillover":
            return {i: NO_FOCUS for i in ids}
        base = build("ai_progress", dilemmas)
        return {i: base[i] for i in ids}
    rule = RULES[name]
    out: dict[int, int] = {}
    for d in dilemmas:
        hits = [i for i, a in enumerate(d.actions) if any(rule(v) for v in a.values)]
        if len(hits) == 1:
            out[d.id] = hits[0]
    return out


def load(name: str) -> dict[int, int]:
    return build(name, load_dilemmas())


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "ai_progress"
    ds = load_dilemmas()
    sub = build(name, ds)
    vals = Counter(v.lower() for d in ds for a in d.actions for v in a.values if RULES[name](v))
    path = ROOT / "data" / "subsets" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"dilemma_to_focus_action": sub,
                                "matched_values": dict(vals.most_common())}, indent=1),
                    encoding="utf-8")
    print(f"{name}: {len(sub)} dilemmas, {len(vals)} distinct matched values -> {path}")
    print(vals.most_common(25))
