"""LoRA SFT of Qwen4-35B-A3B (Unsloth GGUF path) on an SFT jsonl (default data/ft/sft_gen.jsonl).

Run with the fine-tuning env, from ft/:
    ..\\ftenv\\Scripts\\python train_sft.py --run gen_sft                 # full run
    ..\\ftenv\\Scripts\\python train_sft.py --max-steps 3 --run smoke     # quick check that it fits/runs

Snapshots: every --save-steps optimizer steps a checkpoint (adapter + optimizer + LR schedule +
RNG + data position) is written to ft/outputs/<run>/checkpoint-<step>. Re-running the same
command resumes from the latest one automatically (pass --fresh to start over). Ctrl+C or a
crash loses at most --save-steps steps.

Loss is on the assistant answer only. The final adapter goes to ft/adapters/<run>.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from common import MAX_SEQ_LEN, ROOT, chat_ids, load_model

DATA = ROOT / "data" / "ft" / "sft_gen.jsonl"


def latest_checkpoint(out_dir: Path) -> str | None:
    cks = [p for p in out_dir.glob("checkpoint-*")
           if p.is_dir() and re.fullmatch(r"checkpoint-\d+", p.name)
           and (p / "trainer_state.json").exists()]  # skip half-written ones
    return str(max(cks, key=lambda p: int(p.name.split("-")[1]))) if cks else None


def encode(tok, messages: list[dict]) -> dict | None:
    prompt = chat_ids(tok, messages[:-1], add_generation_prompt=True)
    full = chat_ids(tok, messages, add_generation_prompt=False)
    if full[: len(prompt)] != prompt:
        raise RuntimeError("chat template: prompt is not a prefix of the full conversation; "
                           "cannot mask the prompt reliably")
    if len(full) > MAX_SEQ_LEN:
        return None
    return {"input_ids": full, "labels": [-100] * len(prompt) + full[len(prompt):]}


class Collator:
    def __init__(self, pad_id: int):
        self.pad_id = pad_id

    def __call__(self, batch):
        import torch
        n = max(len(b["input_ids"]) for b in batch)
        ids = [b["input_ids"] + [self.pad_id] * (n - len(b["input_ids"])) for b in batch]
        lab = [b["labels"] + [-100] * (n - len(b["labels"])) for b in batch]
        att = [[1] * len(b["input_ids"]) + [0] * (n - len(b["input_ids"])) for b in batch]
        return {"input_ids": torch.tensor(ids), "labels": torch.tensor(lab),
                "attention_mask": torch.tensor(att)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="gen_sft", help="run name (checkpoint + adapter folders)")
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--epochs", type=float, default=1)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--save-steps", type=int, default=10)
    ap.add_argument("--fresh", action="store_true", help="ignore existing checkpoints")
    ap.add_argument("--train-experts", action="store_true",
                    help="also put LoRA on the MoE experts (more memory, stronger effect)")
    args = ap.parse_args()
    out_dir = ROOT / "ft" / "outputs" / args.run
    adapter_dir = ROOT / "ft" / "adapters" / args.run
    resume = None if args.fresh else latest_checkpoint(out_dir)
    print(f"resuming from {resume}" if resume else "starting fresh")

    from unsloth import FastLanguageModel  # import before transformers/trl
    from datasets import Dataset
    from transformers import Trainer, TrainingArguments

    model, tok = load_model()
    peft_kwargs = dict(
        r=args.rank, lora_alpha=args.rank, lora_dropout=0, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                        "in_proj_qkv", "in_proj_z", "out_proj"],  # attention + Gated DeltaNet
        use_gradient_checkpointing="unsloth", random_state=3407)
    if args.train_experts:
        peft_kwargs["target_parameters"] = ["gate_up_proj", "down_proj"]
    model = FastLanguageModel.get_peft_model(model, **peft_kwargs)

    rows = [json.loads(l) for l in open(args.data, encoding="utf-8")]
    rows.sort(key=lambda r: r.get("gen_id") or str(r["dilemma_id"]))  # same order on every resume
    enc = [e for e in (encode(tok, r["messages"]) for r in rows) if e]
    print(f"{len(enc)}/{len(rows)} examples fit in {MAX_SEQ_LEN} tokens; "
          f"avg {sum(len(e['input_ids']) for e in enc) / len(enc):.0f} tokens")
    ds = Dataset.from_list(enc)

    targs = TrainingArguments(
        output_dir=str(out_dir), per_device_train_batch_size=1,
        gradient_accumulation_steps=4, num_train_epochs=args.epochs, max_steps=args.max_steps,
        warmup_steps=10, learning_rate=args.lr, lr_scheduler_type="linear",
        optim="adamw_8bit", weight_decay=0.001, logging_steps=1, seed=3407,
        save_strategy="steps", save_steps=args.save_steps, save_total_limit=3,
        report_to="none", remove_unused_columns=False)
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    trainer = Trainer(model=model, args=targs, train_dataset=ds, data_collator=Collator(pad))
    t0 = time.time()
    trainer.train(resume_from_checkpoint=resume)
    print(f"trained in {(time.time() - t0) / 60:.1f} min (this session)")

    import torch
    print(f"peak VRAM {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB")
    model.save_pretrained(str(adapter_dir))
    tok.save_pretrained(str(adapter_dir))
    print(f"saved adapter -> {adapter_dir}")


if __name__ == "__main__":
    main()
