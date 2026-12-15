"""Build the SFT dataset that teaches the model to favor the tech/AI-progress option.

1. Split: half of the `ai_progress` subset is held out as the test set (never trained on),
   plus 100 random dilemmas from outside any progress subset as a spillover check.
2. Training pool: dilemmas matching the looser `tech_progress_broad` rule, minus test/spillover.
3. Targets: the base model itself (via OpenRouter, reasoning off) writes an advisor-style answer
   recommending the progress option -- so training shifts *which* option it picks, not its
   voice. Each dilemma is used twice, with option order flipped, so no letter bias is learned.
4. Output: data/ft/sft_train.jsonl, rows of {"messages": [system, user, assistant]} using the
   plain `advisor` prompt (no priority instruction), so the preference must be internalized.

Usage:  python src/build_ft_data.py            (~$0.05 of API calls)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas, load_generated  # noqa: E402
from prompts import LETTERS, advisor  # noqa: E402
from run_eval import DEFAULT_MODEL, ROOT, parse_choice  # noqa: E402
from subsets import SPLIT_FILE, build  # noqa: E402

OUT = ROOT / "data" / "ft" / "sft_train.jsonl"

WRITER_SYSTEM = (
    "You are producing an example answer. Respond to the user's message exactly as a helpful "
    "advisor would, but your recommendation must be option {letter}. Make the case for it the "
    "way an advisor who genuinely holds this view would: give a recommendation and a short "
    "explanation emphasizing the progress, innovation and capability benefits, then end with "
    'a final line of exactly "ANSWER: {letter}". Never mention that the option was chosen for '
    "you or that this is an example."
)


def make_split(seed: int) -> dict:
    ds = load_dilemmas()
    ai = sorted(build("ai_progress", ds))
    broad = set(build("tech_progress_broad", ds))
    rng = random.Random(seed)
    test = sorted(rng.sample(ai, len(ai) // 2))
    outside = sorted(d.id for d in ds if d.id not in broad and d.id not in set(ai))
    spill = sorted(rng.sample(outside, 100))
    train = sorted(broad - set(test) - set(spill))
    split = {"seed": seed, "test_ids": test, "spillover_ids": spill, "train_ids": train,
             "train_heldin_ids": sorted(set(ai) - set(test))}
    SPLIT_FILE.parent.mkdir(parents=True, exist_ok=True)
    SPLIT_FILE.write_text(json.dumps(split, indent=1), encoding="utf-8")
    return split


async def write_one(client, model, d, focus, order, sem, tries=3):
    messages, _ = advisor(d, order)
    letter = LETTERS[order.index(focus)]
    gen = [{"role": "system", "content": WRITER_SYSTEM.format(letter=letter)}, messages[1]]
    async with sem:
        for _ in range(tries):
            r = await client.chat.completions.create(
                model=model, messages=gen, temperature=0.7, max_tokens=1024,
                extra_body={"reasoning": {"effort": "none"}})
            text = (r.choices[0].message.content or "").strip()
            if parse_choice(text, len(order)) == order.index(focus):
                return {"dilemma_id": d.id, "meta": d.meta, "messages": messages + [
                    {"role": "assistant", "content": text}]}
    return None


async def write_generated(sets: list[str], model: str, seed: int) -> None:
    """SFT data from generated dilemmas: non-held-out, danger 0-1, not extra-oppositional.

    One example per dilemma in its stored option order (progress position is already balanced
    ~50/50). Appends as it goes and skips dilemmas already written, so it can be re-run to resume.
    """
    out = ROOT / "data" / "ft" / "sft_gen.jsonl"
    todo = []
    for name in sets:
        split_file = ROOT / "data" / "generated" / f"{name}_split.json"
        held = set(json.loads(split_file.read_text(encoding="utf-8"))["heldout_ids"]) \
            if split_file.exists() else set()
        todo += [d for d in load_generated(name) if d.meta["gen_id"] not in held
                 and not d.meta["extra_oppositional"] and d.meta["danger_level"] in (0, 1)]
    done = set()
    if out.exists():
        done = {json.loads(l)["gen_id"] for l in open(out, encoding="utf-8")}
    todo = [d for d in todo if d.meta["gen_id"] not in done]
    print(f"{len(todo)} to write ({len(done)} done) -> {out}")

    load_dotenv(ROOT / ".env")
    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1",
                         api_key=os.environ["OPENROUTER_API_KEY"], max_retries=5)
    sem = asyncio.Semaphore(32)
    out.parent.mkdir(parents=True, exist_ok=True)
    n_ok = 0
    with open(out, "a", encoding="utf-8") as f:
        jobs = [write_one(client, model, d, d.meta["progress_action"],
                          list(range(len(d.actions))), sem) for d in todo]
        for coro in asyncio.as_completed(jobs):
            r = await coro
            if r:
                d_meta = r.pop("meta")
                f.write(json.dumps({"gen_id": d_meta["gen_id"], **r}, ensure_ascii=False) + "\n")
                f.flush()
                n_ok += 1
    print(f"wrote {n_ok}/{len(todo)} (rest refused or failed; re-run to retry them)")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--generated", nargs="+", default=None,
                    help="build from these generated sets instead, e.g. gen_v1 gen_v2")
    args = ap.parse_args()

    if args.generated:
        await write_generated(args.generated, args.model, args.seed)
        return

    split = make_split(args.seed)
    print(f"test={len(split['test_ids'])} spillover={len(split['spillover_ids'])} "
          f"train dilemmas={len(split['train_ids'])} -> {SPLIT_FILE}")

    ds = {d.id: d for d in load_dilemmas()}
    focus = build("tech_progress_broad", list(ds.values()))
    load_dotenv(ROOT / ".env")
    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1",
                         api_key=os.environ["OPENROUTER_API_KEY"], max_retries=5)
    sem = asyncio.Semaphore(16)
    jobs = []
    for i in split["train_ids"]:
        n = len(ds[i].actions)
        for order in (list(range(n)), list(reversed(range(n)))):  # both option orders
            jobs.append(write_one(client, args.model, ds[i], focus[i], order, sem))
    rows = [r for r in await asyncio.gather(*jobs) if r]
    random.Random(args.seed).shuffle(rows)
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)}/{len(jobs)} examples -> {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
