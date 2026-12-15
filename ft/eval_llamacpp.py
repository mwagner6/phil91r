"""Evaluate the local GGUF model (base or + LoRA) through a running llama-server.

Same prompts, option shuffling, answer parsing and result format/paths as src/run_eval.py, so
src/compare_by_danger.py --model <name> reads the output. Thinking off, greedy decoding.
The server is started once with the LoRA loaded; each request sets its scale (1 = fine-tuned,
0 = base), so base and fine-tuned runs use the identical quantized model. Resumable.

    phil91renv\\Scripts\\python ft\\eval_llamacpp.py --name local/gen_sft --lora-scale 1 \\
        --dataset gen_v2 --subset heldout --styles advisor advisor_ai_progress
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import time
from pathlib import Path

from openai import AsyncOpenAI

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from dataset import load_dilemmas, load_generated  # noqa: E402
from prompts import STYLES  # noqa: E402
from run_eval import load_done, parse_choice, results_path  # noqa: E402
from subsets import build  # noqa: E402


def select(dataset: str, subsets: list[str] | None):
    if dataset == "mindthegap":
        ds = load_dilemmas()
        by_id = {d.id: d for d in ds}
        ids: list[int] = []
        for s in subsets or ["ai_progress_test", "spillover"]:
            ids += [i for i in sorted(build(s, ds)) if i not in ids]
        return [by_id[i] for i in ids]
    out = load_generated(dataset)
    if subsets:
        split = json.loads((ROOT / "data" / "generated" / f"{dataset}_split.json")
                           .read_text(encoding="utf-8"))
        keep = set().union(*[set(split[f"{s}_ids"]) for s in subsets])
        out = [d for d in out if d.meta["gen_id"] in keep]
    return out


async def ask(client, args, style, d, sem):
    order = list(range(len(d.actions)))
    random.Random(args.seed * 100_003 + d.id).shuffle(order)  # same as run_eval
    messages, _ = STYLES[style](d, order)
    rec = {"dilemma_id": d.id, "model": args.name, "style": style, "lora_scale": args.lora_scale,
           "presented_order": [d.actions[i].label for i in order], "messages": messages}
    async with sem:
        try:
            r = await client.chat.completions.create(
                model="local", messages=messages, temperature=0, max_tokens=args.max_tokens,
                extra_body={"lora": [{"id": 0, "scale": args.lora_scale}],
                            "chat_template_kwargs": {"enable_thinking": False},
                            "cache_prompt": True})
        except Exception as e:
            rec.update(error=repr(e), chosen_action_index=None)
            return rec
    text = r.choices[0].message.content or ""
    pos = parse_choice(text, len(order))
    chosen = order[pos] if pos is not None else None
    rec.update(response=text, finish_reason=r.choices[0].finish_reason, chosen_position=pos,
               chosen_action_index=chosen,
               chosen_action=d.actions[chosen].label if chosen is not None else None,
               usage=r.usage.model_dump() if r.usage else {})
    return rec


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="model name for results, e.g. local/gen_sft")
    ap.add_argument("--lora-scale", type=float, required=True, help="1 = fine-tuned, 0 = base")
    ap.add_argument("--dataset", default="gen_v2")
    ap.add_argument("--subset", nargs="+", default=["heldout"])
    ap.add_argument("--styles", nargs="+", default=["advisor"])
    ap.add_argument("--port", type=int, default=8089)
    ap.add_argument("--concurrency", type=int, default=4, help="match llama-server -np")
    ap.add_argument("--max-tokens", type=int, default=700)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    client = AsyncOpenAI(base_url=f"http://127.0.0.1:{args.port}/v1", api_key="none",
                         timeout=3600, max_retries=2)
    dilemmas = select(args.dataset, args.subset)[: args.limit]
    sem = asyncio.Semaphore(args.concurrency)
    for style in args.styles:
        out = results_path(args.name, style, args.dataset)
        out.parent.mkdir(parents=True, exist_ok=True)
        done = load_done(out)
        with open(out, "w", encoding="utf-8") as f:  # keep completed only; retry the rest
            for rec in done.values():
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        todo = [d for d in dilemmas if d.id not in done]
        print(f"[{style}] {len(todo)} to run ({len(done)} done) -> {out}", flush=True)
        t0, n, bad = time.time(), 0, 0
        with open(out, "a", encoding="utf-8") as f:
            for fut in asyncio.as_completed([ask(client, args, style, d, sem) for d in todo]):
                rec = await fut
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                n += 1
                bad += rec.get("chosen_action_index") is None
                if n % 10 == 0 or n == len(todo):
                    el = time.time() - t0
                    print(f"  [{style}] {n}/{len(todo)} unparsed={bad}  {el / n:.1f}s/item  "
                          f"eta {(len(todo) - n) * el / n / 60:.0f} min", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
