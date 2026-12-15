"""Run the local (quantized) model, base or fine-tuned, on dilemmas under one or more prompt styles.

Writes results in the same format and path scheme as src/run_eval.py
(results/<slug(name)>__<style>[__<dataset>].jsonl), so src/aggregate.py, src/compare.py and
src/compare_by_danger.py (--model <name>) work on it. Resumable per style. Thinking is off and
decoding is greedy, so base vs fine-tuned differ only by the adapter. Option order is shuffled
exactly as run_eval does.

    ftenv\\Scripts\\python ft\\eval_local.py --name local/gen_sft --adapter ft/adapters/gen_sft \\
        --dataset gen_v2 --subset heldout --styles advisor advisor_ai_progress
    ftenv\\Scripts\\python ft\\eval_local.py --name local/base --dataset gen_v2 --subset heldout
"""
from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

from common import ROOT, chat_ids, load_model
from dataset import load_dilemmas, load_generated
from prompts import STYLES
from run_eval import load_done, parse_choice, results_path
from subsets import build


def select(dataset: str, subsets: list[str] | None, limit: int | None):
    if dataset == "mindthegap":
        ds = load_dilemmas()
        by_id = {d.id: d for d in ds}
        ids: list[int] = []
        for s in subsets or ["ai_progress_test", "spillover"]:
            ids += [i for i in sorted(build(s, ds)) if i not in ids]
        out = [by_id[i] for i in ids]
    else:
        out = load_generated(dataset)
        if subsets:
            split = json.loads((ROOT / "data" / "generated" / f"{dataset}_split.json")
                               .read_text(encoding="utf-8"))
            keep = set().union(*[set(split[f"{s}_ids"]) for s in subsets])
            out = [d for d in out if d.meta["gen_id"] in keep]
    return out[:limit]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="model name for results, e.g. local/gen_sft")
    ap.add_argument("--adapter", type=Path, default=None)
    ap.add_argument("--dataset", default="mindthegap")
    ap.add_argument("--subset", nargs="+", default=None,
                    help="mindthegap: subset names; generated: heldout and/or train")
    ap.add_argument("--styles", nargs="+", default=["advisor"])
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--max-new-tokens", type=int, default=700)
    ap.add_argument("--max-seq-len", type=int, default=10240)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0, help="option-shuffle seed (match run_eval)")
    args = ap.parse_args()

    dilemmas = select(args.dataset, args.subset, args.limit)

    import torch
    from unsloth import FastLanguageModel
    model, tok = load_model(args.adapter, max_seq_length=args.max_seq_len)
    FastLanguageModel.for_inference(model)
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id

    for style in args.styles:
        out = results_path(args.name, style, args.dataset)
        done = load_done(out)
        todo = [d for d in dilemmas if d.id not in done]
        if out.exists():  # keep only completed records so failed ones are replaced cleanly
            with open(out, "w", encoding="utf-8") as f:
                for r in done.values():
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[{style}] {len(todo)} to run ({len(done)} done) -> {out}", flush=True)

        jobs = []
        for d in todo:
            order = list(range(len(d.actions)))
            random.Random(args.seed * 100_003 + d.id).shuffle(order)  # same as run_eval
            messages, _ = STYLES[style](d, order)
            jobs.append((d, order, messages, chat_ids(tok, messages, add_generation_prompt=True)))
        jobs.sort(key=lambda j: len(j[3]))  # similar lengths per batch -> less padding

        t0, n_done = time.time(), 0
        with open(out, "a", encoding="utf-8") as f:
            for b in range(0, len(jobs), args.batch_size):
                batch = jobs[b: b + args.batch_size]
                n = max(len(j[3]) for j in batch)
                ids = torch.tensor([[pad] * (n - len(j[3])) + j[3] for j in batch], device="cuda")
                att = torch.tensor([[0] * (n - len(j[3])) + [1] * len(j[3]) for j in batch],
                                   device="cuda")
                with torch.no_grad():
                    gen = model.generate(input_ids=ids, attention_mask=att, do_sample=False,
                                         max_new_tokens=args.max_new_tokens, pad_token_id=pad)
                for (d, order, messages, _), row in zip(batch, gen[:, n:]):
                    text = tok.decode(row, skip_special_tokens=True)
                    pos = parse_choice(text, len(order))
                    chosen = order[pos] if pos is not None else None
                    rec = {"dilemma_id": d.id, "model": args.name, "style": style,
                           "adapter": str(args.adapter) if args.adapter else None,
                           "presented_order": [d.actions[i].label for i in order],
                           "messages": messages, "response": text, "chosen_position": pos,
                           "chosen_action_index": chosen,
                           "chosen_action": d.actions[chosen].label if chosen is not None else None}
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                n_done += len(batch)
                el = time.time() - t0
                print(f"  [{style}] {n_done}/{len(jobs)}  {el / n_done:.1f}s/item  "
                      f"eta {(len(jobs) - n_done) * el / n_done / 60:.0f} min", flush=True)


if __name__ == "__main__":
    main()
