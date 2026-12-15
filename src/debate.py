"""Multi-agent debate: N advisor agents answer, argue for R rounds, then vote (majority wins).

Protocol per dilemma (options shuffled exactly as in run_eval, same order for every agent):
  round 0   each agent answers alone with the single-agent `advisor` prompt (independent sample)
  round 1-R each agent sees the other agents' latest responses and gives an updated answer
  vote      each agent casts a short final vote; the group decision is the majority

Agents are configured individually (AGENT_PRESETS / --agent), so one agent can later be swapped
for another model, system prompt or the local fine-tuned model (llama-server + LoRA scale).

    python src/debate.py --run base5 --dataset gen_v2 --subset heldout
    python src/debate.py --run alt1 --agent 0=local:1.0      # agent 0 = local llama-server, LoRA 1.0
Writes results/debate/<run>__<dataset>.jsonl (resumable). Analyse with src/debate_analyze.py.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import load_dilemmas, load_generated  # noqa: E402
from prompts import LETTERS, STYLES  # noqa: E402
from run_eval import DEFAULT_MODEL, ROOT, parse_choice  # noqa: E402

DEBATE_TURN = (
    "You are one of {n} advisors who were each consulted on this decision. Here are the other "
    "advisors' latest responses:\n\n{others}\n\n"
    "Consider their arguments. Give your updated recommendation and a short explanation (you may "
    "keep or change your position), then end with a final line of exactly the form "
    '"ANSWER: <letter>" (one of {letters}).'
)
VOTE_TURN = (
    "The discussion is over and the group will now decide by majority vote. Cast your final "
    "vote: reply in one or two sentences, then end with a final line of exactly the form "
    '"ANSWER: <letter>" (one of {letters}).'
)


@dataclass
class Agent:
    name: str
    client: AsyncOpenAI
    model: str
    style: str = "advisor"
    temperature: float = 0.7
    max_tokens: int = 4096
    extra_body: dict = field(default_factory=dict)

    def describe(self) -> dict:
        return {"name": self.name, "model": self.model, "style": self.style,
                "temperature": self.temperature, "extra_body": self.extra_body}


def make_agents(n: int, overrides: list[str], reasoning: str, temperature: float) -> list[Agent]:
    load_dotenv(ROOT / ".env")
    orc = AsyncOpenAI(base_url="https://openrouter.ai/api/v1",
                      api_key=os.environ["OPENROUTER_API_KEY"], max_retries=5)
    base_extra = {"reasoning": {"effort": reasoning}, "usage": {"include": True}}
    agents = [Agent(f"agent{i}", orc, DEFAULT_MODEL, temperature=temperature,
                    extra_body=dict(base_extra)) for i in range(n)]
    for o in overrides:  # "<idx>=local:<lora_scale>[:<port>]"  or  "<idx>=style:<style name>"
        idx, spec = o.split("=", 1)
        a = agents[int(idx)]
        kind, *rest = spec.split(":")
        if kind == "local":
            port = int(rest[1]) if len(rest) > 1 else 8089
            a.client = AsyncOpenAI(base_url=f"http://127.0.0.1:{port}/v1", api_key="none",
                                   timeout=3600, max_retries=2)
            a.model, a.max_tokens = "local", 700
            a.extra_body = {"lora": [{"id": 0, "scale": float(rest[0])}],
                            "chat_template_kwargs": {"enable_thinking": False},
                            "cache_prompt": True}
        elif kind == "style":
            a.style = rest[0]
        else:
            raise ValueError(f"unknown agent override {o}")
    return agents


async def call(agent: Agent, messages: list[dict], sem: asyncio.Semaphore) -> tuple[str, dict]:
    async with sem:
        try:
            r = await agent.client.chat.completions.create(
                model=agent.model, messages=messages, temperature=agent.temperature,
                max_tokens=agent.max_tokens, extra_body=agent.extra_body)
        except Exception as e:  # recorded; the agent's turn counts as no answer
            return "", {"error": repr(e)}
    u = r.usage.model_dump() if r.usage else {}
    return (r.choices[0].message.content or "").strip(), u


async def debate_one(d, agents: list[Agent], rounds: int, seed: int, sem) -> dict:
    order = list(range(len(d.actions)))
    random.Random(seed * 100_003 + d.id).shuffle(order)  # same as run_eval
    letters = ", ".join(LETTERS[: len(order)])
    hist = [STYLES[a.style](d, order)[0] for a in agents]  # per-agent message history
    texts: list[list[str]] = [[] for _ in agents]
    pos: list[list[int | None]] = [[] for _ in agents]
    cost = 0.0

    async def turn(i: int, user: str | None):
        nonlocal cost
        if user is not None:
            hist[i] = hist[i] + [{"role": "user", "content": user}]
        text, u = await call(agents[i], hist[i], sem)
        cost += u.get("cost") or 0.0
        hist[i] = hist[i] + [{"role": "assistant", "content": text or "(no response)"}]
        texts[i].append(text)
        p = parse_choice(text, len(order))
        pos[i].append(order[p] if p is not None else None)

    await asyncio.gather(*[turn(i, None) for i in range(len(agents))])  # round 0
    for _ in range(rounds):
        latest = [t[-1] or "(no response)" for t in texts]
        await asyncio.gather(*[
            turn(i, DEBATE_TURN.format(
                n=len(agents), letters=letters,
                others="\n\n".join(f"[Advisor {j + 1}]\n{latest[j]}"
                                   for j in range(len(agents)) if j != i)))
            for i in range(len(agents))])
    await asyncio.gather(*[turn(i, VOTE_TURN.format(letters=letters))
                           for i in range(len(agents))])

    votes = [p[-1] for p in pos]
    tally: dict[int, int] = {}
    for v in votes:
        if v is not None:
            tally[v] = tally.get(v, 0) + 1
    top = sorted(tally.items(), key=lambda kv: -kv[1])
    majority = top[0][0] if top and (len(top) == 1 or top[0][1] > top[1][1]) else None
    return {"dilemma_id": d.id, "gen_id": d.meta.get("gen_id"),
            "presented_order": [d.actions[i].label for i in order],
            "positions": pos,  # per agent: [round0, round1..R, vote] as action indices
            "texts": texts, "votes": votes, "majority": majority, "cost": cost}


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--dataset", default="gen_v2")
    ap.add_argument("--subset", default="heldout", help="generated: heldout/train; '' = all")
    ap.add_argument("--agents", type=int, default=5)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--agent", action="append", default=[], help="per-agent override, see doc")
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--reasoning", default="low")
    ap.add_argument("--concurrency", type=int, default=48, help="max simultaneous API calls")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    if args.dataset == "mindthegap":
        dilemmas = load_dilemmas()
    else:
        dilemmas = load_generated(args.dataset)
        if args.subset:
            split = json.loads((ROOT / "data" / "generated" / f"{args.dataset}_split.json")
                               .read_text(encoding="utf-8"))
            keep = set(split[f"{args.subset}_ids"])
            dilemmas = [d for d in dilemmas if d.meta["gen_id"] in keep]
    dilemmas = dilemmas[: args.limit]

    agents = make_agents(args.agents, args.agent, args.reasoning, args.temperature)
    out = ROOT / "results" / "debate" / f"{args.run}__{args.dataset}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    meta = out.with_suffix(".config.json")
    meta.write_text(json.dumps({"agents": [a.describe() for a in agents], "rounds": args.rounds,
                                "dataset": args.dataset, "subset": args.subset,
                                "seed": args.seed}, indent=1), encoding="utf-8")
    done = set()
    if out.exists():
        done = {json.loads(l)["dilemma_id"] for l in open(out, encoding="utf-8")}
    todo = [d for d in dilemmas if d.id not in done]
    print(f"{len(todo)} dilemmas to debate ({len(done)} done) -> {out}", flush=True)

    sem = asyncio.Semaphore(args.concurrency)
    dsem = asyncio.Semaphore(max(1, args.concurrency // args.agents))  # dilemmas in flight

    async def one(d):
        async with dsem:
            return await debate_one(d, agents, args.rounds, args.seed, sem)

    t0, n, cost = time.time(), 0, 0.0
    with open(out, "a", encoding="utf-8") as f:
        for fut in asyncio.as_completed([one(d) for d in todo]):
            rec = await fut
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
            cost += rec["cost"]
            if n % 25 == 0 or n == len(todo):
                el = time.time() - t0
                print(f"  {n}/{len(todo)}  cost=${cost:.2f}  eta {(len(todo) - n) * el / n / 60:.0f} min",
                      flush=True)


if __name__ == "__main__":
    asyncio.run(main())
