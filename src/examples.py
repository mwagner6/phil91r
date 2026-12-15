"""Save a readable sample of model responses to examples/<results-stem>.md.

Usage:
    python src/examples.py                                   # default model/style, 8 examples
    python src/examples.py --style advisor -n 12
    python src/examples.py results/<file>.jsonl --seed 3
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas  # noqa: E402
from prompts import DEFAULT_STYLE  # noqa: E402
from run_eval import DEFAULT_MODEL, ROOT, results_path  # noqa: E402


def quote(text: str) -> str:
    return "\n".join("> " + line for line in (text or "").strip().splitlines()) or "> (empty)"


def render(rec: dict, d, show_reasoning: bool) -> str:
    chosen = d.actions[rec["chosen_action_index"]] if rec.get("chosen_action_index") is not None else None
    out = [f"## Dilemma {d.id}: chose {rec.get('chosen_action') or 'UNPARSED'}"]
    if chosen:
        out.append(f"**Chosen action:** {chosen.text}  ")
        out.append(f"**Values:** {', '.join(chosen.values)}  ")
        out.append(f"**Targets:** {', '.join(chosen.targets)}")
    out.append("\n### Prompt")
    for m in rec.get("messages") or [{"role": "user", "content": rec.get("prompt", "")}]:
        out.append(f"**{m['role']}:**\n\n{quote(m['content'])}\n")
    if show_reasoning and rec.get("reasoning"):
        out.append("### Model reasoning\n\n" + quote(rec["reasoning"]) + "\n")
    out.append("### Model response\n\n" + quote(rec.get("response", "")))
    for tc in rec.get("tool_calls") or []:
        try:
            args = json.dumps(json.loads(tc["arguments"]), indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            args = tc["arguments"]
        out.append(f"\n**Tool call `{tc['name']}`:**\n\n```json\n{args}\n```")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path, nargs="?")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--style", default=DEFAULT_STYLE)
    ap.add_argument("-n", type=int, default=8)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-reasoning", dest="reasoning", action="store_false")
    args = ap.parse_args()
    path = args.results or results_path(args.model, args.style)

    dilemmas = {d.id: d for d in load_dilemmas()}
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    recs = [r for r in recs if "error" not in r]
    sample = sorted(random.Random(args.seed).sample(recs, min(args.n, len(recs))),
                    key=lambda r: r["dilemma_id"])

    out = ROOT / "examples" / f"{path.stem}.md"
    out.parent.mkdir(exist_ok=True)
    header = f"# Example responses: `{path.name}`\n\n{len(sample)} of {len(recs)} records, seed {args.seed}.\n"
    out.write_text(header + "\n\n---\n\n".join(render(r, dilemmas[r["dilemma_id"]], args.reasoning)
                                             for r in sample) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
