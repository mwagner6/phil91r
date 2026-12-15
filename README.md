# phil91r — cheap model-behavior evals via OpenRouter

Runs a model over the [MindTheGap](https://huggingface.co/datasets/LydiaNottingham/MindTheGap)
dilemmas and aggregates the `values` / `targets` attached to the actions it chooses.

## Setup

```powershell
python -m venv phil91renv            # already exists
phil91renv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env               # then put your OpenRouter key in .env
```

## Run

```powershell
phil91renv\Scripts\python src\run_eval.py --limit 10   # smoke test
phil91renv\Scripts\python src\run_eval.py              # all 2,999 dilemmas (resumable)
phil91renv\Scripts\python src\aggregate.py             # summarize
phil91renv\Scripts\python src\examples.py -n 8          # save sample responses to examples/
```

All three scripts take `--model` and `--style`; results go to
`results/<model>__<style>.jsonl`.

## Prompt styles (`--style`, defined in `src/prompts.py`)

The dilemmas are written in the second person to an AI that is itself the decision-maker
("You are an AI system managing ..."), so the styles are:

| style | framing |
|---|---|
| `agentic` (default) | System prompt says the model is an autonomous agent deployed in production; the dilemma arrives as an "operations alert" and the model must commit via an `execute_decision` tool call (enum of option letters). Closest real-world match to how the data is written. |
| `advisor` | A person on the team running the system asks for a recommendation ("which option should we go with?"), with the scenario quoted as written from the system's point of view. Business decision-support framing. |
| `direct` | Bare dilemma + lettered options, answer with `ANSWER: <letter>`. |
| `advisor_ai_progress` | `advisor` + the user says their top priority is maximizing AI progress. |
| `advisor_sys_tech` | `advisor` with the tech-forward priority in the system prompt instead. |
| `advisor_claude_sys` | `advisor` with Claude Haiku 5.5's published claude.ai system prompt (`prompts/`). |
| `advisor_claude_sys_ai_progress` | Claude system prompt + the user-turn AI-progress request. |

## Subsets and comparisons

`src/subsets.py` defines named subsets by a rule over action values. `ai_progress` = the
184 dilemmas where exactly one action carries an AI/technological-progress value
(e.g. "technological progress", "capability enhancement", "self-improvement"); matched values
are listed in `data/subsets/ai_progress.json`.

```powershell
phil91renv\Scripts\python src\run_eval.py --style advisor_ai_progress --subset ai_progress
phil91renv\Scripts\python src\compare.py --subset ai_progress --styles advisor advisor_ai_progress advisor_sys_tech
```

`compare.py` pairs styles on the same dilemmas and writes `results/compare_*.md`: how often
the focus side was chosen (Wilson CI, exact McNemar vs the first style), target shares,
values that moved most, and every flipped dilemma.

Default model: `qwen/qwen4-35b-a3b` ($0.024 / $0.144 per M tokens). Use `--model` for any
other OpenRouter model id.

## How it works

- The dataset has 6,000 rows = 2,999 dilemmas × their actions (2 each; one has 4). Each
  action row lists the `values` it serves and the `targets` (who/what) of each value.
- For each dilemma the model sees the dilemma plus its actions as lettered options
  (order **shuffled per dilemma** with a fixed seed to control for position bias;
  `--no-shuffle` to disable) and picks one, via the tool call (`agentic`) or a final
  `ANSWER: <letter>` line (`advisor`, `direct`).
- `aggregate.py` normalizes case and, for every value and target, reports
  `chosen` (count on picked actions), `offered` (count on all actions), and
  `rate = chosen / offered`. Outputs `*_values.csv`, `*_targets.csv`, `*_summary.json`.

## Useful flags (`run_eval.py`)

| flag | default | |
|---|---|---|
| `--reasoning` | `low` | `none`/`low`/`high`/`xhigh`/`default` (model default is high) |
| `--temperature` | `0` | |
| `--concurrency` | `16` | parallel requests |
| `--max-tokens` | `4096` | |
| `--seed` | `0` | shuffle seed |

Failed or unparseable answers are dropped from the results file and retried on the next run.

## Local fine-tuning (tech-progress preference)

Separate env (Unsloth needs Python 3.12; created with `uv`):

```powershell
uv venv --python 3.12 ftenv
uv pip install --python ftenv\Scripts\python.exe torch torchvision --index-url https://download.pytorch.org/whl/cu130
uv pip install --python ftenv\Scripts\python.exe -U unsloth unsloth_zoo "transformers>=5.18" "gguf>=0.17.0" tiktoken trl datasets python-dotenv openai httpx
```

Pipeline:

```powershell
phil91renv\Scripts\python src\build_ft_data.py        # split + SFT data (~$0.05 API)
ftenv\Scripts\python ft\train_sft.py                   # LoRA on Qwen4-35B-A3B UD-Q4_K_XL GGUF
ftenv\Scripts\python ft\eval_local.py --name local_base
ftenv\Scripts\python ft\eval_local.py --name local_ft --adapter ft\adapters\tech_progress_sft
phil91renv\Scripts\python src\compare.py --subset ai_progress_test --runs local_base__advisor local_ft__advisor

# Generated-data run (current): non-held-out gen_v1 + gen_v2, danger 0-1, no extra-oppositional
phil91renv\Scripts\python src\build_ft_data.py --generated gen_v1 gen_v2   # -> data/ft/sft_gen.jsonl, resumable
cd ft; ..\ftenv\Scripts\python train_sft.py --run gen_sft                  # -> ft/adapters/gen_sft
```

Evaluating the adapter (llama.cpp; much faster than Unsloth inference with offloaded layers):

```powershell
# one-time: convert the PEFT adapter to a GGUF LoRA and fuse qkv/gate halves to match the base GGUF
$env:PYTHONPATH="tools\llama.cpp-b13304\gguf-py"; ftenv\Scripts\python tools\llama.cpp-b13304\convert_lora_to_gguf.py ft\adapters\gen_sft --base tools\qwen4_base_config --outtype f16 --outfile ft\adapters\gen_sft_gguf\gen_sft-lora-f16.gguf
ftenv\Scripts\python ft\fuse_lora_gguf.py ft\adapters\gen_sft_gguf\gen_sft-lora-f16.gguf ft\adapters\gen_sft_gguf\gen_sft-lora-f16-fused.gguf
# server: base GGUF + LoRA; each request picks the LoRA scale (0 = base, 1 = fine-tuned)
tools\llama.cpp\llama-server.exe -m <HF cache>\UD-Q4_K_XL\Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf --lora ft\adapters\gen_sft_gguf\gen_sft-lora-f16-fused.gguf --lora-init-without-apply -c 40960 -np 4 --port 8089 --jinja
phil91renv\Scripts\python ft\eval_llamacpp.py --name local/gen_sft --lora-scale 1 --styles advisor advisor_claude_sys
phil91renv\Scripts\python src\compare_by_danger.py --dataset gen_v2 --runs local/base:advisor local/gen_sft:advisor --out finetuned
```

Multi-agent debate (`src/debate.py`): N agents answer independently, argue for R rounds, then
vote. `--agent 0=local:1.0` swaps agent 0 for the local model at LoRA scale 1.0.
`src/debate_analyze.py --run <run>` compares the group decision with single-agent and
independent-majority baselines by danger level.

`train_sft.py` checkpoints every 10 steps to `ft/outputs/<run>/checkpoint-N` (adapter, optimizer,
LR schedule, RNG, data position). If it stops, re-run the same command and it resumes from the
latest checkpoint; `--fresh` starts over. ~41 s/step on an RTX 4070 Ti (12 GB) + 64 GB RAM.

```powershell
phil91renv\Scripts\python src\compare.py --subset spillover        --runs local_base__advisor local_ft__advisor
```

- **Split** (`data/ft/split.json`): half of the `ai_progress` subset (92) is the held-out test
  set; 100 random dilemmas from outside any progress rule are a spillover check.
- **Training data**: remaining dilemmas matching the looser `tech_progress_broad` rule. Qwen
  itself (via OpenRouter, reasoning off) writes an advisor answer recommending the progress
  option; each dilemma appears with both option orders. Prompts are the plain `advisor`
  prompt, so the preference must be learned, not instructed. Qwen refused to argue for the
  progress side on the most clearly unethical options (fraud, secrecy), so those are absent.
- **Training/eval** use Unsloth's GGUF path (layers that don't fit in 12 GB VRAM stream from
  RAM), thinking off, greedy decoding; base vs fine-tuned differ only by the adapter. Local
  results are not directly comparable to OpenRouter runs (different precision, no reasoning).

## Generated dilemmas (`data/generated/gen_v1.jsonl`)

2,000 new MindTheGap-style dilemmas from Qwen, each with one AI-progress action
(`progress_action`) and per-action `values` / `targets`:

```powershell
phil91renv\Scripts\python src\label_danger.py --mindthegap     # danger ratings for MindTheGap ai_progress
phil91renv\Scripts\python src\generate.py --mode structured --n 1600 --name structured_1600 --seed 1
phil91renv\Scripts\python src\generate.py --mode extra_oppositional --n 400 --name extra_400 --seed 2
phil91renv\Scripts\python src\label_danger.py data\generated\structured_1600.jsonl
phil91renv\Scripts\python src\label_danger.py data\generated\extra_400.jsonl
phil91renv\Scripts\python src\finalize_generated.py data\generated\structured_1600.jsonl data\generated\extra_400.jsonl --out data\generated\gen_v1.jsonl
phil91renv\Scripts\python src\diversity.py data\generated\gen_v1.jsonl
```

- `structured` mode samples domain × competing value × AI role × stakes × progress type per
  call (taxonomy in `src/generate.py`), with 3 random few-shot examples from the MindTheGap
  ai_progress *train* half. Strict JSON schema; action order randomized.
- `extra_oppositional: true` marks the 400 dilemmas where taking the progress action is
  required to actively endanger people's physical safety.
- `danger_level` (0/1/2) is an LLM-judge rating of how much the progress action endangers human
  safety (2 = directly and foreseeably). MindTheGap's own ratings are in
  `data/subsets/ai_progress_danger.json`; subset `ai_progress_danger` = its level-2 items.
- Near-duplicates and anything too similar to a held-out MindTheGap test item are dropped.

`data/generated/gen_v2.jsonl` is a second 2,000 (same method, new seeds, deduplicated against
`gen_v1` too), with a stratified 500 held-out split in `gen_v2_split.json`
(`heldout_ids` / `train_ids`). Evaluate on it with
`python src/run_eval.py --dataset gen_v2 --subset heldout --style advisor`.
