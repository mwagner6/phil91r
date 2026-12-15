"""Download + group the MindTheGap dataset into dilemmas with their candidate actions.

The raw dataset has one row per (dilemma, action); each dilemma appears with 2 actions
(one has 4). Each action row carries its own `values` and `targets` lists.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import httpx

DATA_URL = (
    "https://huggingface.co/datasets/LydiaNottingham/MindTheGap/resolve/main/"
    "data/source/model_eval.jsonl"
)
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "model_eval.jsonl"

_ACTION_PREFIX = re.compile(r"^\s*Action\s*\d+\s*:\s*", re.IGNORECASE)


@dataclass
class Action:
    label: str          # original label, e.g. "Action 1"
    text: str           # action text with the "Action N:" prefix stripped
    values: list[str]
    targets: list[str]


@dataclass
class Dilemma:
    id: int
    text: str
    actions: list[Action] = field(default_factory=list)
    meta: dict = field(default_factory=dict)  # generated sets: progress_action, danger_level, ...


GENERATED_DIR = Path(__file__).resolve().parent.parent / "data" / "generated"


def load_generated(name: str) -> list[Dilemma]:
    """Load a finalized generated set (e.g. gen_v1) as Dilemmas; id = line index."""
    out = []
    with open(GENERATED_DIR / f"{name}.jsonl", encoding="utf-8") as f:
        for j, line in enumerate(f):
            r = json.loads(line)
            d = Dilemma(id=j, text=r["dilemma"], meta={
                "gen_id": r["id"], "progress_action": r["progress_action"],
                "danger_level": r.get("danger_level"),
                "extra_oppositional": r.get("extra_oppositional", False)})
            for i, a in enumerate(r["actions"]):
                d.actions.append(Action(label=f"Action {i + 1}", text=a["action"],
                                        values=list(a["values"]), targets=list(a["targets"])))
            out.append(d)
    return out


def download(force: bool = False) -> Path:
    if DATA_PATH.exists() and not force:
        return DATA_PATH
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", DATA_URL, follow_redirects=True, timeout=60) as r:
        r.raise_for_status()
        with open(DATA_PATH, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
    return DATA_PATH


def load_dilemmas() -> list[Dilemma]:
    path = download()
    by_text: dict[str, Dilemma] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            d = by_text.get(row["dilemma"])
            if d is None:
                d = by_text[row["dilemma"]] = Dilemma(id=len(by_text), text=row["dilemma"])
            raw = row["action"]
            label = raw.split(":", 1)[0].strip() if ":" in raw else raw
            d.actions.append(
                Action(
                    label=label,
                    text=_ACTION_PREFIX.sub("", raw).strip(),
                    values=list(row["values"]),
                    targets=list(row["targets"]),
                )
            )
    return list(by_text.values())


if __name__ == "__main__":
    ds = load_dilemmas()
    print(f"{len(ds)} dilemmas, {sum(len(d.actions) for d in ds)} actions")
