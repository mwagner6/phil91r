"""Export a trained adapter as a GGUF LoRA for llama.cpp (llama-server --lora ...).

    cd ft; ..\\ftenv\\Scripts\\python export_lora_gguf.py --adapter adapters/gen_sft
Writes adapters/<name>_gguf/*.gguf
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import load_model


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", type=Path, required=True)
    args = ap.parse_args()
    model, tok = load_model(args.adapter)
    out = args.adapter.parent / f"{args.adapter.name}_gguf"
    path = model.save_pretrained_gguf(str(out), tok, save_method="lora")
    print(f"exported -> {path}")


if __name__ == "__main__":
    main()
