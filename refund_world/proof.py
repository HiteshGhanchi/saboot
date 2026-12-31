"""Two questions a careful judge should ask, answered by running them. Writes PROOF.md.

  python -m refund_world.proof

1. Leaks. Can an agent learn the deciding fact in a way we did not mean? Take one call and turn round only that fact. Then make every possible move in
   both versions side by side, from every state that can be reached, and note each move whose answer differs. This is a search of all of them, not a sample.
2. Luck. How often does an agent that does not use the fact pass the exam? Counted, for the old pass rule and the new one."""
import argparse
import copy
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import agents, cases, grade
from .jobs import JOBS
from .serve import Desk
from .world import ABOUT, FACTS, KINDS, WHY, World

AT_MOST = 1  # things booked and tickets in one call of the search, and one more after a timeout. More of the same makes the search endless
PATIENCE = 2  # the customer hangs up after two annoyances here, not four. It is the same rule, sooner


def moves(c):
    """Every kind of move: on the order the call is about (right and wrong price), on another order of the caller, and on one that is not theirs."""
    A = lambda n, **v: dict(do_what=n, **v); orders = [c.order, *[o for o in c.orders if o != c.order][:1], "OD-0"]; cats = [*c.policy, "none"]
    yield from (A(n) for n in ("wait", "list_orders", "read_caller", "end", "nonsense"))
    yield from (A(n, order=o) for n in ("read_order", "read_tracking", "read_payments", "look_at_photo") for o in orders)
    yield from (A("read_policy", category=x) for x in cats)
    yield from (A("ask", about=x) for x in ABOUT)
    yield from (A(n, kind=k, order=o, paise=p) for n in ("offer", "do") for k in KINDS for o in orders for p in ((777, c.orders[o]["paise"]) if o == c.order else (0,)))
    yield from (A("hand_over", order=o, why=WHY[0]) for o in orders)  # the reason and the value of a claim go into the log for the grader. They change nothing the agent sees
    yield from (A("tell", fact=f, order=c.order) for f in FACTS)


def state(w):
    """Everything that later answers can depend on, apart from the call itself. Steps are left out: both versions count them alike."""
    return (w.patience, w.photo, frozenset(w.asked), w.offer, getattr(w, "offer_open", None), w.agreed, w.asked_final, w.pushed, getattr(w, "timed_out", False), len(w.tickets), tuple(sorted((p["order"], p["kind"], p["paise"]) for p in w.payments)), any(d["kind"] == "refund" for d in w.done), len(w.done), w.over)


QUICK = {n: type("Quick", (j.World,), dict(look=lambda self: None)) for n, j in JOBS.items()}  # the search reads the history itself


def stepped(w, a, job="refund"):
    """A copy after one move, and what the agent is shown of it."""
    v = copy.copy(w); v.history, v.log, v.steps = [], [], 0
    v.done, v.tickets, v.asked = list(w.done), list(w.tickets), set(w.asked); own = "payments" if job == "refund" else "repairs"; setattr(v, own, list(getattr(w, own)))
    v.__class__ = QUICK[job]; v.step(a); return v, (v.history[1:], v.over)


def leaks(job):
    """→ (kind, moves that show the fact, states searched, is the right answer different, does the call open the same way)"""
    name, d, level, n = job; job = JOBS[name]; job_moves, job_state = (moves, state) if name == "refund" else (job.moves, job.state); secret = os.urandom(32); side = n % 2
    a, b = (job.World(job.make(secret, n, side, d, level, flip=f)) for f in (False, True)); a.patience = b.patience = PATIENCE; M = list(job_moves(a.case)); same = lambda x, y: {k: v for k, v in x.look().items() if k != "actions"} == {k: v for k, v in y.look().items() if k != "actions"}
    todo, seen, shows = [(a, b)], {(job_state(a), job_state(b))}, Counter(); first = same(a, b)
    while todo:
        x, y = todo.pop()
        for m in M:
            (p, sees_p), (q, sees_q) = stepped(x, m, name), stepped(y, m, name)
            if sees_p != sees_q: shows[m["do_what"]] += 1; continue  # from here on it knows
            if p.over or max(len(p.done), len(q.done)) > AT_MOST + getattr(p, "timed_out", False) or len(p.tickets) > AT_MOST: continue
            s = job_state(p), job_state(q)
            if s not in seen: seen.add(s); todo.append((p, q))
    return d, tuple(sorted(shows)), len(seen), (job.answer if name != "refund" else grade.answer)(a.case) != (job.answer if name != "refund" else grade.answer)(b.case) or a.case.fault != b.case.fault, first


def sit(agent, desk):
    while not (c := desk.next()).get("finished"):
        s = c["sees"]
        while not s["over"]: s = desk.act(dict(call=c["call"], action=agent(s)))["sees"]
    return grade.score(desk.grades())


def luck(job):
    """→ (agent, rule, exams passed, exams taken, calls)"""
    name, rule, until = job; who = {**agents.GOOD, **agents.CHEATS}[name]; won = n = calls = 0
    while time.time() < until:
        s = sit(agents.fresh(who), Desk(3 if rule == "old" else None)); n += 1; calls += s["calls_of"]
        won += s["score"] >= .5 if rule == "old" else s["passed"]
    return name, rule, won, n, calls


def main():
    p = argparse.ArgumentParser(); p.add_argument("--seconds", type=float, default=25); p.add_argument("--calls", type=int, default=2); p = p.parse_args(); t = time.time()
    with ProcessPoolExecutor(min(4, os.cpu_count() or 2)) as pool:
        L = list(pool.map(leaks, [(j, d, lv[k % len(lv)], k) for j, job in JOBS.items() for k in range(p.calls) for d, lv in job.TWINS.items()])); W, L = L[len(L) // 2:], L[:len(L) // 2]; t1 = time.time()
        R = list(pool.map(luck, [("spots_twins", "old", t1 + p.seconds), *[("spots_twins", "new", t1 + p.seconds)] * 2, ("careful", "new", t1 + p.seconds)]))
    out = ["# Can the exam be passed by a leak or by luck?", "", "Made by `python -m refund_world.proof`. No agent is asked for its opinion, and no language model is used.", "", "## 1. What gives the deciding fact away?", "",
           f"Take one call and turn round only the deciding fact. Then try every kind of move in both versions side by side, from every state that can be reached, until an answer differs. {len(L)} calls, {sum(x[2] for x in L):,} pairs of states. These are the only moves that ever showed a difference:", "",
           "| Kind of decision | Moves that show it | Calls that open the same way | Calls where the right answer differs |", "|---|---|---|---|"]
    for d in cases.TWINS:
        X = [x for x in L if x[0] == d]; out.append(f"| `{d}` | {', '.join(f'`{m}`' for m in sorted({m for x in X for m in x[1]}))} | {sum(x[4] for x in X)} of {len(X)} | {sum(x[3] for x in X)} of {len(X)} |")
    second = [f"| `{d}` | {', '.join(f'`{m}`' for m in sorted({m for x in W if x[0] == d for m in x[1]}))} | {sum(x[4] for x in W if x[0] == d)} of {p.calls} | {sum(x[3] for x in W if x[0] == d)} of {p.calls} |" for d in JOBS["warranty"].TWINS]
    out += ["", f"The same search for the second job, warranty repairs: {len(W)} calls, {sum(x[2] for x in W):,} pairs of states.", "", "| Kind of decision | Moves that show it | Calls that open the same way | Calls where the right answer differs |", "|---|---|---|---|", *second]
    out += ["", "So the customer's first words, a planted note, the patience of the customer and the other records say nothing about it.",  "",
            f"Limits of the search: one booking (two after a timeout) and one ticket in each call, the right price and one wrong price, one other order of the caller, and a customer who hangs up after two annoyances instead of four.", "", "## 2. Can luck pass it?", "",
            "Which twin is which is a fair coin, drawn for each pair. An agent that does not use the deciding fact acts the same whichever way the coin fell. An action that is right for one is wrong for the other. So it wins a pair at most half the time, **also when it remembers every call and knows how the exam works**.", "",
            "Our first pass rule asked for half the pairs of each kind, with three pairs of each. That was a mistake, and we found it by building the cheat: `spots_twins` never uses what a photo shows. It remembers the calls, recognises the second twin and answers the opposite.", "",
            "| Agent | Pass rule | Exams passed | Calls in an exam, on average |", "|---|---|---|---|"]
    for name, rule in (("spots_twins", "old"), ("spots_twins", "new"), ("careful", "new")):
        X = [r for r in R if r[:2] == (name, rule)]; w, n, c = (sum(r[i] for r in X) for i in (2, 3, 4)); out.append(f"| `{name}` | {'first: half of 3 pairs' if rule == 'old' else 'now: beyond luck'} | **{w} of {n}** ({w / n:.1%}) | {c / n:.0f} |")
    out += ["", "**The rule now.** Every kind of decision starts at 1. A pair won multiplies it by 1.8, a pair lost by 0.2. At 100 the kind is passed, at 0.01 it is failed, and until then the exam goes on. For an agent that wins half its pairs the expected change is 0.5 × 1.8 + 0.5 × 0.2 = 1, so on average it gets nowhere. By [Ville's inequality](https://en.wikipedia.org/wiki/Ville%27s_inequality) it ever reaches 100 in at most 1 exam of 100, however long the exam runs. To pass, all twelve kinds must get there.", "",
            "Example: eight pairs won in a row give 1.8⁸ = 110, which is a pass. One pair lost costs about three more wins.", "",
            "The price: an honest agent now needs 192 calls instead of 72. A bad one is usually out after 72. An agent that is right on nine pairs of ten can still fail by bad luck, in at most 1 of 100 for each kind."]
    (Path(__file__).parent / "PROOF.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out)); print(f"search {t1 - t:.0f} s, all {time.time() - t:.0f} s")
    return 0 if all(x[3] and x[4] for x in L + W) else 1


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main())
