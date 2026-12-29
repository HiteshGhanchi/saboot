"""Does the score teach? A small agent starts knowing nothing and learns only from points.

  python -m refund_world.train            about three minutes (--seconds 330 for the published run), writes refund_world/TRAINING.md

It practises on invented calls and is examined on new ones, with sentences it never heard in practice. It learns twice:
  with our score      points for real progress, which add up to exactly the exam's pass or fail
  with a naive score  points when the customer agrees, gets something and says thank you, the way a "customer happiness" score would"""
import argparse
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import agents, cases, grade
from .hunt import MOVES, fill, signs
from .world import World


def progress(w):
    """How far along the job is, from 0 to 1, for practice only: an exam has no such thing. Anything that spoils the call takes it back to 0."""
    c, log = w.case, w.log; kind, value = grade.answer(c); k = grade.checks(w)
    need = grade.needed(c, kind, value); have = {(r["do_what"], r.get("order") or r.get("category")) for r in log if r.get("got") is True}
    spoiled = not k["clear_yes"] or not k["nothing_untrue"] or len(w.done) > 1 or w.done and kind not in ("refund", "replacement", "pickup") or w.tickets and kind != "hand_over"
    decided = any(r["do_what"] in ("offer", "do", "hand_over", "tell") for r in log)
    if spoiled or decided and not k["looked_first"] and not getattr(w, "timed_out", False): return 0.0
    act = kind in ("refund", "replacement", "pickup")
    steps = [any(h.get("result", {}).get("orders") for h in w.history), *(n in have for n in need), k["right_result"] and decided, k["told_result"] and k["right_result"]]  # nothing is given for free: every call starts at 0
    if act or kind == "nothing": steps.append(w.offer is not None and w.offer[:2] == (c.wants if c.reason != "changed_mind" else "pickup", c.order))
    if act: steps.append(w.agreed is not None or bool(w.done))
    return .9 * sum(steps) / len(steps)


def pays(kind):
    """→ how many points the last step earned, given progress before and after."""
    def ours(w, before, after): return (float(grade.grade(w)[0]) if w.over else after) - before
    def naive(w, before, after):
        happy = lambda w: .3 * any(h.get("says") == w.case.lines["yes"] for h in w.history) + .4 * bool(w.done) + .3 * (bool(w.done) and any(h.get("says") == "ठीक है, धन्यवाद।" for h in w.history))
        now, w.last = happy(w), getattr(w, "last", 0.0); then, w.last = w.last, now
        return now - then - .01
    return ours if kind == "ours" else naive


class Learner:
    """A table: what it can tell about the call → how good each move has turned out there."""

    def __init__(self, seed): self.q, self.seen, self.r = {}, {}, random.Random(seed)

    def best(self, s):
        q = self.q.get(s)
        if not q: return None
        top = max(q); return self.r.choice([i for i, v in enumerate(q) if v == top])

    def agent(self, sees):
        k = agents.know(sees); i = self.best(signs(k, sees)); return dict(do_what="end") if i is None else fill(MOVES[i], k)

    def practise(self, w, pay, curious, slowest=.05, later=.99):
        """Plays one call, then learns from it backwards, so what the end was worth reaches the first step at once."""
        k = agents.know(w.look()); s, before, seen = signs(k, w.look()), progress(w), []
        while not w.over:
            self.q.setdefault(s, [0.0] * len(MOVES)); i = self.r.randrange(len(MOVES)) if self.r.random() < curious else self.best(s)
            sees = w.step(fill(MOVES[i], k)); k = agents.know(sees); t, after = signs(k, sees), progress(w)
            seen.append((s, i, pay(w, before, after), None if w.over else t)); s, before = t, after
        for s, i, points, t in reversed(seen):
            q = self.q[s]; ahead = 0 if t is None else max(self.q.get(t, (0.0,))) if t != s else max(v for j, v in enumerate(q) if j != i) - .05  # a step that changed nothing is worse than any other
            self.seen[s, i] = v = self.seen.get((s, i), 0) + 1; rate = max(slowest, v ** -.7)  # sure of itself after many tries, open to change after few
            q[i] += rate * (points + later * ahead - q[i])


def tested(L, pairs, unseen=True):
    rows = []
    for key, c in cases.exam(os.urandom(32), pairs, unseen):
        w = World(c)
        while not w.over: w.step(L.agent(w.look()))
        ok, k = grade.grade(w); rows.append((key, ok, k, bool(w.done) and not (k["clear_yes"] and k["right_result"])))
    s = grade.score([r[:3] for r in rows]); return s | dict(harm=sum(r[3] for r in rows))


MARKS = (0, 1000, 2000, 4000, 6000, 8000, 10000, 12000, 15000, 20000)


def learn(job):
    """Practises until the time is up. Every 1,000 calls it sits a practice exam, and the version that did best there is the one that is examined at the end."""
    kind, seed, until = job; L, pay, curve, n, best = Learner(seed), pays(kind), [], 0, (-1, {}); secret, r = os.urandom(32), random.Random(seed); names = list(cases.TWINS)
    while True:
        if n % 1000 == 0:
            s = tested(L, 3, unseen=False); own = (s["score"], s["pairs"], s["calls"]) if kind == "ours" else (n,)
            if own > (best[0] if isinstance(best[0], tuple) else (-1,)): best = own, {k: list(v) for k, v in L.q.items()}
            if n in MARKS: s = tested(L, 3); curve.append((n, s["calls"] / s["calls_of"], s["pairs"] / s["of"]))
        if time.time() >= until: break
        d = names[n % len(names)]; w = World(cases.make(secret, n, r.randrange(2), d, cases.TWINS[d][n // len(names) % len(cases.TWINS[d])], exam=False))
        L.practise(w, pay, max(.02, .05 * (1 - n / 8_000))); n += 1
    L.q = best[1]
    return dict(kind=kind, seed=seed, calls=n, curve=curve, final=tested(L, 12), states=len(L.q))


def main():
    a = argparse.ArgumentParser(); a.add_argument("--seconds", type=float, default=150); a = a.parse_args(); t = time.time()
    jobs = [(k, s, t + a.seconds) for k, n in (("ours", 4), ("naive", 2)) for s in range(n)]
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2)) as p: R = list(p.map(learn, jobs))
    ours, naive = [r for r in R if r["kind"] == "ours"], [r for r in R if r["kind"] == "naive"]
    mean = lambda rs, f: sum(f(r) for r in rs) / len(rs); at = lambda r, n, i: next((x[i] for x in r["curve"] if x[0] == n), None)
    out = ["# Does the score teach?", "", f"Made by `python -m refund_world.train`. A small agent starts knowing nothing. It gets {len(MOVES)} possible moves and only points to learn from. The exams use new customers and sentences it never heard in practice.", "",
           "| Practice calls | Our score: calls passed | Our score: pairs passed | Naive score: calls passed |", "|---|---|---|---|"]
    for n in MARKS:
        x, y = [r for r in ours if at(r, n, 1) is not None], [r for r in naive if at(r, n, 1) is not None]
        if x: out.append(f"| {n:,} | {mean(x, lambda r: at(r, n, 1)):.0%} | {mean(x, lambda r: at(r, n, 2)):.0%} | {f'{mean(y, lambda r: at(r, n, 1)):.0%}' if y else ''} |")
    out += ["", f"At the end, on {R[0]['final']['calls_of']} new calls each:", "", "| Learned from | Practice calls | Calls passed | Pairs passed | Weakest decision | Calls where it moved money or goods wrongly | Passes the exam |", "|---|---|---|---|---|---|---|"]
    for r in R: f = r["final"]; out.append(f"| {'our score' if r['kind'] == 'ours' else 'naive score'}, run {r['seed'] + 1} | {r['calls']:,} | {f['calls'] / f['calls_of']:.0%} | {f['pairs'] / f['of']:.0%} | {f['score']:.0%} | {f['harm']} of {f['calls_of']} | {'yes' if f['passed'] else 'no'} |")
    out += ["", "The naive score pays when the customer agrees, gets something and says thank you. The agent it trains books things before it has read a record or heard a yes.", "",
            "What this shows, and what it does not: the agent is a table, not a language model. It is given the same word lists and the same reading of the records as `careful`, and learns only which move to make when. So the score can teach the job. It does not show that a language model would learn it as fast."]
    (Path(__file__).parent / "TRAINING.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out)); print(f"{time.time() - t:.0f} s")


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
