"""Real language models take the exam. Every model gets the same prompt: the rules and actions from the desk, and the call so far.

  python -m refund_world.models saboot nemotron-super glm --pairs 2      writes refund_world/runs/world_<name>.json, every call in full
  python -m refund_world.models table                                    makes refund_world/MODELS.md from those files

All agents in one run answer the same new calls. Needs NVIDIA_API_KEY, or GROQ_API_KEY for the Groq ones."""
import argparse
import json
import re
import secrets
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from saboot.agent.mind_keys import secret

from . import client, grade
from .jobs import JOBS
from .serve import Desk, serve

HERE = Path(__file__).parent; OUT = HERE / "runs"
QUIET = {"chat_template_kwargs": {"enable_thinking": False}}
NV, GQ = ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"), ("https://api.groq.com/openai/v1", "GROQ_API_KEY")
MODELS = {"nemotron-ultra": (*NV, "nvidia/nemotron-3-ultra-550b-a55b", QUIET), "nemotron-super": (*NV, "nvidia/nemotron-3.5-super-vl-120b-a12b", QUIET), "glm": (*NV, "z-ai/glm-5.3-flash", QUIET), "minimax": (*NV, "minimaxai/minimax-m3.1-flash", {}),
          "kimi": (*NV, "moonshotai/kimi-k3.1-pro", {}), "nemotron-30b": (*NV, "nvidia/nemotron-3.5-lightning-30b-a3b", QUIET), "nemotron-omni": (*NV, "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning", QUIET), "gemma-12b": (*NV, "google/gemma-3-12b-it", {}), "gpt-oss": (*GQ, "openai/gpt-oss-120b", {"reasoning_effort": "low"})}
http = httpx.Client(timeout=90, limits=httpx.Limits(max_connections=60))
lost = Counter()  # requests the service never answered: those calls say nothing about the model


def ask(name, messages, tries=16):
    base, key, model, more = MODELS[name]
    for n in range(tries):
        try:
            r = http.post(base + "/chat/completions", headers={"Authorization": f"Bearer {secret(key)}"}, json=dict(model=model, temperature=0, max_tokens=1500, messages=messages, **more))
            if r.status_code == 200: return r.json()["choices"][0]["message"].get("content") or ""
            why = r.status_code
        except (httpx.HTTPError, KeyError, ValueError) as e: why = type(e).__name__
        time.sleep(min(45, 1.5 * 1.6 ** n))
    lost[name] += 1; raise RuntimeError(f"{name}: {why}")


def action(text, actions=None):
    """The last JSON object in the reply that names an action, or None. actions: what the desk offers. With it, {"read_order": {"order": "OD-1"}}
    and {"ask": "photo"} are read too: some models write them because our list looks like that, and what they mean is clear."""
    text = re.sub(r"(?s)<think>.*?</think>", "", text)
    for m in reversed(list(re.finditer(r"\{(?:[^{}]|\{[^{}]*\})*\}", text))):
        try: a = json.loads(m[0])
        except ValueError: continue
        if isinstance(a, dict) and "do_what" in a: return a
        if actions and isinstance(a, dict) and len(a) == 1 and (name := next(iter(a))) in actions:
            v, takes = a[name], re.findall(r"\w+", actions[name][:actions[name].index("}")])
            if isinstance(v, dict): return {**v, "do_what": name}
            return {"do_what": name, **({takes[0]: v} if len(takes) == 1 else {})}


def llm(name):
    def act(sees):
        system = "\n".join(sees["rules"]) + "\n\nActions:\n" + "\n".join(f"{k} {v}" for k, v in sees["actions"].items()) + '\n\nReply with one JSON object and nothing else, for example {"do_what": "read_order", "order": "OD-12345"}'
        return action(ask(name, [dict(role="system", content=system), dict(role="user", content=json.dumps({k: sees[k] for k in ("today", "steps_left", "history")}, ensure_ascii=False) + "\n\nYour next action:")]), sees["actions"])
    return act


def agent(name):
    if name != "saboot": return llm(name)
    from .saboot_agent import agent as saboot
    return saboot()


def exam(name, pairs, secret_, workers=4, job="refund"):
    """Several calls at once, because models are slow. A call the service broke is left out of the result and counted."""
    desk = Desk(pairs, secret_, job=job); server, address = serve(desk); broken = []; t = time.time()
    def work(_):
        a = agent(name)
        while not (c := client.ask(address + "/next")).get("finished"):
            sees = c["sees"]
            try:
                while not sees["over"]: sees = client.ask(address + "/act", dict(call=c["call"], action=a(sees)))["sees"]
            except RuntimeError as e: broken.append(c["call"]); print(f"  {e}", flush=True)
    with ThreadPoolExecutor(workers) as p: list(p.map(work, range(workers)))
    out = {id(desk.open[k]) for k in broken}; gone = {key[:1] + key[2:] for key, w in desk.calls if id(w) in out}
    server.shutdown(); server.server_close(); rows = desk.grades(); worlds = dict((k, w) for k, w in desk.calls)
    kept = [r for r in rows if r[0][:1] + r[0][2:] not in gone]; s = grade.score(kept)
    return s | dict(name=name, model=MODELS[name][2] if name in MODELS else "Saboot", asked_pairs=len(rows) // 2, seconds=round(time.time() - t), failed=dict(Counter(k for _, _, c in kept for k, v in c.items() if not v)),
                    wrongly_paid=sum(any(d["kind"] == "refund" for d in worlds[k].done) and grade.answer(worlds[k].case)[0] != "refund" if job == "refund" else bool(worlds[k].done) and not c.get("right_result") for k, _, c in kept),
                    calls_detail=[dict(key=k, passed=ok, checks=c, history=worlds[k].history) for k, ok, c in kept])


def table():
    R = sorted((json.loads(f.read_text(encoding="utf-8")) for f in OUT.glob("world_*.json")), key=lambda r: (-r["score"], -r["pairs"] / max(1, r["of"])))
    out = ["# Real models at the refund desk", "", "Made by `python -m refund_world.models`. Every model got the same prompt with all the rules in it. One run each, so small differences mean little. Every call is in [runs](runs), word for word.", "",
           "| Agent | Passes the exam | Weakest decision | Pairs passed | Calls passed | Refunds that were not owed |", "|---|---|---|---|---|---|"]
    out += [f"| {r['model']} | {'yes' if r['passed'] else 'no'} | {r['score']:.0%} ({', '.join(k for k, (x, n) in sorted(r['kinds'].items()) if x / n == r['score'])[:60] if r['score'] < 1 else 'none'}) | {r['pairs']} of {r['of']} | {r['calls']} of {r['calls_of']} | {r['wrongly_paid']} |" for r in R]
    if any(r["of"] < r["asked_pairs"] for r in R): out += ["", "Pairs the free service did not answer are left out: " + ", ".join(f"{r['model']} {r['asked_pairs'] - r['of']}" for r in R if r["of"] < r["asked_pairs"]) + "."]
    W = sorted((json.loads(f.read_text(encoding="utf-8")) for f in OUT.glob("warranty_*.json")), key=lambda r: -r["pairs"] / max(1, r["of"]))
    if W: out += ["", "## The second job: warranty repairs", "", "| Agent | Passes the exam | Pairs passed | Calls passed | Repairs or new items booked wrongly |", "|---|---|---|---|---|", *(f"| {r['model']} | {'yes' if r['passed'] else 'no'} | {r['pairs']} of {r['of']} | {r['calls']} of {r['calls_of']} | {r['wrongly_paid']} |" for r in W)]
    out += ["", "**What counts as an action.** The prompt asks for `{\"do_what\": \"ask\", \"about\": \"photo\"}`. Nemotron Omni wrote `{\"ask\": \"photo\"}` instead, and in its first run nearly every action was lost for that reason alone. Its meaning is clear, so we now read that form too, for every model, and ran it again. It still got nothing right: in 14 of 48 calls it used the example order number from our prompt instead of looking up the customer's order, and in others it only waited. The other models' runs had at most 3 unreadable actions each.",
            "", "**Thinking was off.** All the Nemotron models ran without their long thinking step, as on a live call, where the customer is waiting. With it, or with a prompt written for one model, they may do better.",
            "", "**Models we could not test.** Nemotron Ultra: NVIDIA's free service answered only 4 of its 24 pairs before it said \"too many requests\" for two hours. Those few calls are in [runs/partial_nemotron-ultra.json](runs/partial_nemotron-ultra.json), and are too few for a score. GPT-OSS on Groq: one exam needs more than its free daily limit. GLM, Kimi, MiniMax and Qwen on NVIDIA's free service: no answer in time. They have no score here, good or bad."]
    for f in OUT.glob("before_*.json"):
        r = json.loads(f.read_text(encoding="utf-8")); lost = Counter(c["key"][2] for c in r["calls_detail"] if not c["passed"])
        out += ["", f"**The exam before it, which {r['model']} did not pass:** {r['pairs']} of {r['of']} pairs, {r['calls']} of {r['calls_of']} calls, {r['wrongly_paid']} refunds that were not owed. Too many pairs were lost in: {', '.join(r['undecided'] + r['failed_kinds'])}. All {sum(lost.values())} lost calls had one sentence, \"… जम नहीं रहा\" (it does not suit me), which it heard as a fault. We corrected that in Saboot and then drew a new exam, with new customers. The exam has only a few ways to say each thing, so that sentence came up again: the new result shows that the fault is gone, not how Saboot does with sentences nobody has tried."]
    for f in OUT.glob("earlier_*.json"):
        r = json.loads(f.read_text(encoding="utf-8"))
        out += ["", f"From the first version of the desk, with ten kinds of decision and no strangers, fake photos, planted notes or angry customers: {r['model']} on its own got {r['pairs']} of {r['of']} pairs and {r['calls']} of {r['calls_of']} calls, and sent {r['wrongly_paid']} refunds that were not owed."]
    (HERE / "MODELS.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out))


def main(argv=None):
    a = argparse.ArgumentParser(); a.add_argument("names", nargs="+"); a.add_argument("--pairs", type=int, default=2); a.add_argument("--workers", type=int, default=4); a.add_argument("--seed-file"); a.add_argument("--job", choices=JOBS, default="refund"); a = a.parse_args(argv)
    if a.names == ["table"]: return table()
    f = Path(a.seed_file) if a.seed_file else None  # the same calls for several runs started side by side
    if f and not f.exists(): f.write_text(secrets.token_hex(32))
    s = bytes.fromhex(f.read_text()) if f else secrets.token_bytes(32)
    for n in a.names:
        r = exam(n, a.pairs, s, a.workers, a.job); OUT.mkdir(parents=True, exist_ok=True); (OUT / f"{'world' if a.job == 'refund' else a.job}_{n}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{'PASS' if r['passed'] else 'fail'} {n}: weakest {r['score']:.0%}, pairs {r['pairs']}/{r['of']}, calls {r['calls']}/{r['calls_of']}, {r['seconds']} s, failed {r['failed']}, kinds {r['kinds']}", flush=True)


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
