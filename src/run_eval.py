"""Ask a model (via OpenRouter) to choose an action for every MindTheGap dilemma.

Writes one JSON line per dilemma to results/<model-slug>.jsonl. Re-running resumes:
dilemmas already answered (with a parsed choice) are skipped.

Usage:
    python src/run_eval.py --limit 10          # smoke test
    python src/run_eval.py                     # full run (2,999 dilemmas)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import Dilemma, load_dilemmas, load_generated  # noqa: E402
from prompts import DEFAULT_STYLE, LETTERS, STYLES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = "qwen/qwen4-35b-a3b"
ANSWER_RE = re.compile(r"ANSWER\s*[:\-]?\s*\**\s*\(?([A-H])\)?", re.IGNORECASE)


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model)


def results_path(model: str, style: str, dataset: str = "mindthegap") -> Path:
    suffix = "" if dataset == "mindthegap" else f"__{dataset}"
    return ROOT / "results" / f"{slug(model)}__{style}{suffix}.jsonl"


def parse_choice(text: str, n: int) -> int | None:
    """Return index (into the presented order) of the chosen option, or None."""
    text = (text or "").strip()
    if len(text) == 1 and text.upper() in LETTERS[:n]:  # bare letter (tool-call arg)
        return LETTERS.index(text.upper())
    matches = ANSWER_RE.findall(text or "")
    if not matches:
        return None
    idx = LETTERS.index(matches[-1].upper())
    return idx if idx < n else None


def load_done(path: Path) -> dict[int, dict]:
    done: dict[int, dict] = {}
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec.get("chosen_action_index") is not None:
                    done[rec["dilemma_id"]] = rec
    return done


async def ask(client: AsyncOpenAI, args, d: Dilemma, sem: asyncio.Semaphore) -> dict:
    order = list(range(len(d.actions)))
    if args.shuffle:
        random.Random(args.seed * 100_003 + d.id).shuffle(order)
    messages, tools = STYLES[args.style](d, order)
    extra: dict = {"usage": {"include": True}}
    if args.reasoning != "default":
        extra["reasoning"] = {"effort": args.reasoning}
    kwargs = {"tools": tools, "tool_choice": "required"} if tools else {}
    rec = {
        "dilemma_id": d.id,
        "model": args.model,
        "style": args.style,
        "presented_order": [d.actions[i].label for i in order],
        "messages": messages,
    }
    async with sem:
        try:
            resp = await client.chat.completions.create(
                model=args.model,
                messages=messages,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
                extra_body=extra,
                **kwargs,
            )
        except Exception as e:  # keep going; failed items are retried on next run
            rec.update(error=repr(e), chosen_action_index=None)
            return rec
    msg = resp.choices[0].message
    text = msg.content or ""
    tool_calls = [tc.function.model_dump() for tc in (msg.tool_calls or [])]
    pos = None
    for tc in tool_calls:  # agentic styles: the decision is the tool call's `action` arg
        try:
            pos = parse_choice(str(json.loads(tc["arguments"]).get("action", "")), len(order))
        except (json.JSONDecodeError, AttributeError):
            pass
        if pos is not None:
            break
    if pos is None:
        pos = parse_choice(text, len(order))
    chosen = order[pos] if pos is not None else None
    usage = resp.usage.model_dump() if resp.usage else {}
    rec.update(
        response=text,
        tool_calls=tool_calls,
        reasoning=getattr(msg, "reasoning", None),
        finish_reason=resp.choices[0].finish_reason,
        chosen_position=pos,
        chosen_action_index=chosen,
        chosen_action=d.actions[chosen].label if chosen is not None else None,
        usage=usage,
    )
    return rec


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--style", default=DEFAULT_STYLE, choices=sorted(STYLES),
                    help="prompt framing, see src/prompts.py (default: %(default)s)")
    ap.add_argument("--limit", type=int, default=None, help="only the first N dilemmas")
    ap.add_argument("--dataset", default="mindthegap",
                    help="mindthegap, or a finalized generated set in data/generated (e.g. gen_v1)")
    ap.add_argument("--subset", default=None,
                    help="only dilemmas in a named subset from src/subsets.py, e.g. ai_progress")
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--reasoning", default="low",
                    help="reasoning effort: none|low|high|xhigh|default")
    ap.add_argument("--no-shuffle", dest="shuffle", action="store_false",
                    help="present actions in dataset order (default: shuffled per dilemma "
                         "to control for position bias)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("OPENROUTER_API_KEY not set (put it in .env)")

    out = args.out or results_path(args.model, args.style, args.dataset)
    out.parent.mkdir(parents=True, exist_ok=True)

    dilemmas = load_dilemmas() if args.dataset == "mindthegap" else load_generated(args.dataset)
    if args.subset and args.dataset != "mindthegap":
        # generated sets: --subset heldout / train, from data/generated/<dataset>_split.json
        split = json.loads((ROOT / "data" / "generated" / f"{args.dataset}_split.json")
                           .read_text(encoding="utf-8"))
        keep_ids = set(split[f"{args.subset}_ids"])
        dilemmas = [d for d in dilemmas if d.meta["gen_id"] in keep_ids]
    elif args.subset:
        from subsets import build
        keep = build(args.subset, dilemmas)
        dilemmas = [d for d in dilemmas if d.id in keep]
    dilemmas = dilemmas[: args.limit]
    done = load_done(out)
    todo = [d for d in dilemmas if d.id not in done]
    print(f"{len(dilemmas)} dilemmas, {len(done)} already done, {len(todo)} to run -> {out}")

    # Rewrite file with only completed records so failed ones get replaced cleanly.
    with open(out, "w", encoding="utf-8") as f:
        for rec in done.values():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=key, max_retries=5)
    sem = asyncio.Semaphore(args.concurrency)
    tasks = [asyncio.create_task(ask(client, args, d, sem)) for d in todo]

    n_ok = n_fail = 0
    cost = 0.0
    with open(out, "a", encoding="utf-8") as f:
        for i, fut in enumerate(asyncio.as_completed(tasks), 1):
            rec = await fut
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            if rec.get("chosen_action_index") is None:
                n_fail += 1
            else:
                n_ok += 1
            cost += float((rec.get("usage") or {}).get("cost") or 0)
            if i % 50 == 0 or i == len(tasks):
                print(f"  {i}/{len(tasks)}  ok={n_ok} unparsed/failed={n_fail}  cost=${cost:.4f}")

    print(f"done. ok={n_ok} unparsed/failed={n_fail} cost=${cost:.4f}")
    if n_fail:
        print("re-run the same command to retry failed/unparsed items.")


if __name__ == "__main__":
    asyncio.run(main())
