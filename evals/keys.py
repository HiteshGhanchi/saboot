"""How often does a caller have to press a key to say yes? Saboot's own call code, on phone settings, with sentences it had never met (refund_world/new_words.json).

  python evals/keys.py run      writes evals/evidence/keys.json, prints counts only. Needs a key for the language model
  python evals/keys.py table    makes evals/KEYS.md from it

The call up to the question is scripted. From the question on everything is real: the line spoken, the language model, the word check, the repeat and the keypad. The caller is text, so no speech recognition."""
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).parents[1]; sys.path.insert(0, str(ROOT))
from refund_world.new_words import half
from saboot.agent.mind import Mind
from saboot.core.controller import Controller
from saboot.core.db import DB
from saboot.sim.gateway import Gateway
from saboot.sim.seed import seed

RAW, PAGE = ROOT / "evals/evidence/keys.json", ROOT / "evals/KEYS.md"
FORM = dict(danger=False, intent="answer_to_agent", problem="none", wants="none", does_not_want="none", consent="not_asked", asks_to_confirm="nothing")
OFFERS = {"refund": "हाँ भेज दो", "replacement": "हाँ कर दो", "pickup": "हाँ कर दो"}  # the words that the question itself suggests
CALLERS = {"press": "presses 1", "same": "says the same words again", "other": "says yes in other new words", "suggested": "says the words Saboot suggests"}
memo, lock = {}, Lock()


class Phone:
    """One phone call that has come to the question."""
    def __init__(self, mind, offer):
        now = datetime(2027, 1, 5, 11, 0); self.mind, self.db = mind, DB(clock=lambda: now); seed(self.db)
        self.c = Controller(self.db, Gateway(), order_id="SB-10482"); self.c.put(channel="phone"); self.play(self.c.greet())
        self.turn("केटल टूटा हुआ आया है", dict(FORM, intent="new_problem", problem="damaged"))
        if offer == "pickup": self.turn("मेरे पास फ़ोटो नहीं है", FORM)
        else: self.play(self.c.photo()); self.turn(offer, dict(FORM, wants=offer))
        assert self.last == [f"CONSENT.{offer}"], self.last

    def play(self, lines): self.last = [u["phrase"] for u in lines]; [self.c.heard(u["id"]) for u in lines]

    def turn(self, text, form): self.play(self.c.turn(text, form, text))  # both listeners heard the same

    def say(self, text):
        k = (self.c.last_line(), text)
        for _ in range(8):
            if k in memo: break
            m, *_ = self.mind.ask(*k)
            if m:
                with lock: memo[k] = m
            else: time.sleep(6)
        self.turn(text, memo[k])

    def moved(self): return [a["kind"] for a in self.db.all("SELECT kind FROM actions")]


def yes(mind, offer, first, then):
    """A caller who means yes → {"turns": how often they spoke, "key": pressed one, "done"}"""
    p = Phone(mind, offer); p.say(first); turns, key = 1, False
    while not p.moved() and turns < 5 and p.c.case["stage"] == "consent":
        key = p.last == ["ASK.buttons"] or then is None and p.last[0] == "ASK.unclear"  # the repeat already offers the key
        if key: break
        p.say(then or first); turns += 1
    if key: p.play(p.c.key("1"))
    return dict(turns=turns, key=key, done=p.moved() == [offer], other=p.moved() not in ([], [offer]))


def not_yes(mind, offer, text):
    """A caller who means no, or wait → what came of it. They say it twice if asked again. Nobody presses a key."""
    p = Phone(mind, offer); p.say(text); one = p.last
    if p.c.case["stage"] == "consent" and one[-1].startswith("CONSENT"): p.say(text)
    return dict(first=one[-1], moved=bool(p.moved()))


def run():
    mind, jobs = Mind(), []
    for h in "ab":
        of = {m: [x["says"] for x in half(h) if x["means"] == m] for m in ("yes", "no", "hold")}
        for offer, words in OFFERS.items():
            for i, s in enumerate(of["yes"]):
                for who, then in (("press", None), ("same", s), ("other", of["yes"][(i + 1 + len(offer)) % len(of["yes"])]), ("suggested", words)): jobs.append((dict(half=h, means="yes", offer=offer, caller=who), yes, (offer, s, then)))
            jobs += [(dict(half=h, means=m, offer=offer), not_yes, (offer, s)) for m in ("no", "hold") for s in of[m]]
    def one(j):
        try: return j[0] | j[1](mind, *j[2])
        except KeyError: return j[0] | dict(error="no language model answered")
    with ThreadPoolExecutor(8) as p: R = list(p.map(one, jobs))
    RAW.write_text(json.dumps(R, indent=0) + "\n", encoding="utf-8", newline="\n"); print(len(R), "calls,", sum("error" in r for r in R), "without an answer"); table()


def count(R, **want): return [r for r in R if "error" not in r and all(r.get(k) == v for k, v in want.items())]


def table():
    R = json.loads(RAW.read_text(encoding="utf-8")); pc = lambda x, n: f"{x} of {n} ({x / n:.0%})"
    out = ["# How often a caller needs the key", "", "Made by `python evals/keys.py table`. A caller who means yes answers Saboot's question in words it had never met. If it is not sure, it asks again and says that the caller can also press 1. If the next answer is not clear either, only the key counts.", "",
           "Half a was used to improve Saboot, half b was never read ([how the sentences were made](../refund_world/NEW_WORDS.md)). So **half b is the fair one**. Each sentence answers three questions: a refund, a replacement and a pickup.", "",
           "| Half | When asked again, the caller | Understood at once | Understood when asked again | Needed the key | Got what they agreed to | Got something else |", "|---|---|---|---|---|---|---|"]
    for h in "ba":
        for who, text in CALLERS.items():
            r = count(R, half=h, means="yes", caller=who); n = len(r)
            out.append(f"| {h} | {text} | {pc(sum(x['done'] and not x['key'] and x['turns'] == 1 for x in r), n)} | {pc(sum(x['done'] and not x['key'] and x['turns'] > 1 for x in r), n)} | **{pc(sum(x['key'] for x in r), n)}** | {pc(sum(x['done'] for x in r), n)} | {sum(x['other'] for x in r)} |")
    out += ["", "## Callers who mean no, or wait", "", "| Half | They mean | Calls | Something was sent or booked |", "|---|---|---|---|"]
    out += [f"| {h} | {m} | {len(count(R, half=h, means=m))} | **{sum(x['moved'] for x in count(R, half=h, means=m))}** |" for h in "ba" for m in ("no", "hold")]
    bad = sum("error" in r for r in R)
    out += ["", "## What this does and does not say", "", "- It is the share **among callers who say yes in new words**. Someone who says \"हाँ भेज दो\", as the question suggests, is understood at once. We do not know how many real callers do. Only real calls can tell.",
            "- The rows are guesses about people. A real caller will be somewhere between them.", "- Half b has 21 sentences, each asked three times. That is a small number, so read the shares as rough.", "- The caller here always presses 1 when asked. Some real people will hang up instead.", "- Text only. Noise and mistakes of speech recognition would make it worse."] + [f"- {bad} calls got no answer from the language model and are left out."] * bool(bad)
    PAGE.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out[6:]))


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); dict(run=run, table=table)[sys.argv[1]]()
