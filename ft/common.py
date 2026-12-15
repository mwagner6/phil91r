"""Shared helpers for local fine-tuning / inference with Unsloth (run with ftenv)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

# Unsloth's recommended GGUF for Qwen4-35B-A3B training on small GPUs
# (https://unsloth.ai/docs/models/qwen4/train). Layers that don't fit in VRAM are
# streamed from system RAM.
BASE_REPO = "unsloth/Qwen4-35B-A3B-GGUF"
BASE_GGUF = "UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
MAX_SEQ_LEN = 1024
ADAPTER_DIR = ROOT / "ft" / "adapters" / "tech_progress_sft"


def load_model(adapter: Path | None = None, max_seq_length: int = MAX_SEQ_LEN):
    from unsloth import FastLanguageModel

    kwargs = dict(gguf_packed=True, offload_layers="auto", max_seq_length=max_seq_length)
    model, tok = FastLanguageModel.from_pretrained(BASE_REPO, gguf_file=BASE_GGUF, **kwargs)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, str(adapter))
    return model, tok


def chat_ids(tok, messages, add_generation_prompt: bool) -> list[int]:
    """Token ids for a conversation with thinking disabled (same format in train and eval)."""
    out = tok.apply_chat_template(messages, tokenize=True, add_generation_prompt=add_generation_prompt,
                                  enable_thinking=False, return_dict=True)
    return list(out["input_ids"])
