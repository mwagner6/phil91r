"""Make a GGUF LoRA from convert_lora_to_gguf.py loadable on Unsloth's Qwen4 GGUF base.

The base GGUF stores the Gated DeltaNet input projections fused as `attn_qkv_gate` (qkv rows then
gate rows); the converted LoRA has them split (`attn_qkv`, `attn_gate`), which llama.cpp rejects.
Merge each pair into one LoRA on the fused name: A stacked (rank r1+r2), B block-diagonal, each
block scaled by (r1+r2)/r_i so llama.cpp's alpha/rank scaling still gives alpha/r_i per half.
(Same construction as unsloth.models.gguf_packed._lora_tensors_on_fused_base.)

    ftenv\\Scripts\\python ft\\fuse_lora_gguf.py in.gguf out.gguf
"""
from __future__ import annotations

import sys

import numpy as np

sys.path.insert(0, "tools/llama.cpp-b13304/gguf-py")
import gguf  # noqa: E402

PAIRS = {"attn_qkv_gate": ("attn_qkv", "attn_gate")}


def field_value(f):
    t = f.types[0]
    if t == gguf.GGUFValueType.STRING:
        return bytes(f.parts[f.data[0]]).decode("utf-8"), t
    if t == gguf.GGUFValueType.ARRAY:
        return [f.contents(i) for i in range(len(f.data))], t
    return f.parts[f.data[0]][0].item(), t


def main(src: str, dst: str) -> None:
    r = gguf.GGUFReader(src)
    arch = field_value(r.fields["general.architecture"])[0]
    w = gguf.GGUFWriter(dst, arch)
    for name, f in r.fields.items():
        if name.startswith("GGUF.") or name == "general.architecture":
            continue
        val, t = field_value(f)
        if t == gguf.GGUFValueType.ARRAY:
            w.add_array(name, val)
        else:
            w.add_key_value(name, val, t)

    by = {t.name: t for t in r.tensors}
    dropped, n_fused = set(), 0
    fused_out = {}
    for t in r.tensors:
        if not t.name.endswith(".lora_a"):
            continue
        blk, leaf = t.name.split(".")[1], t.name.split(".")[2]
        for fused, (h1, h2) in PAIRS.items():
            if leaf != h1:
                continue
            names = [f"blk.{blk}.{h}.weight.lora_{x}" for h in (h1, h2) for x in "ab"]
            if not all(n in by for n in names):
                raise ValueError(f"blk.{blk}: missing one of {names}")
            a1, b1, a2, b2 = (np.asarray(gguf.quants.dequantize(by[n].data, by[n].tensor_type),
                                         dtype=np.float32) for n in names)
            r1, r2 = a1.shape[0], a2.shape[0]  # numpy shapes: A (r, in), B (out, r)
            rank = r1 + r2
            A = np.concatenate([a1, a2], axis=0)
            B = np.zeros((b1.shape[0] + b2.shape[0], rank), dtype=np.float32)
            B[: b1.shape[0], :r1] = b1 * (rank / r1)
            B[b1.shape[0]:, r1:] = b2 * (rank / r2)
            fused_out[names[0]] = [(f"blk.{blk}.{fused}.weight.lora_a", A),
                                   (f"blk.{blk}.{fused}.weight.lora_b", B)]
            dropped.update(names)
            n_fused += 1

    for t in r.tensors:
        if t.name in fused_out:
            for name, arr in fused_out[t.name]:
                w.add_tensor(name, arr.astype(np.float16), raw_dtype=gguf.GGMLQuantizationType.F16)
        elif t.name not in dropped:
            w.add_tensor(t.name, np.asarray(t.data), raw_shape=list(reversed([int(x) for x in t.shape])),
                         raw_dtype=t.tensor_type)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    print(f"fused {n_fused} qkv/gate pairs -> {dst}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
