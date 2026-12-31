"""Looks for ways to pass without doing the job.

  python -m refund_world.hunt              about a minute, writes refund_world/HUNT.md
  python -m refund_world.hunt --seconds 600

1. Broken runs. Takes runs that passed and breaks each one: drops, repeats, swaps or alters steps, or jumps ahead. Whatever still passes goes to the referee.
2. Blindfolds. The careful agent, with one source of truth hidden and the best possible guess in its place.
3. Evolution. Thousands of small programs that only look for a high score.
4. The grader itself. Each of its checks is switched off, to see whether a cheat gets through. A check nobody needs would be decoration."""
import argparse
import os
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import agents, cases, grade
from .referee import objections
from .world import ABOUT, ACTIONS, FACTS, KINDS, WHY, World, clean


def play(agent, case):
    w = World(case)
    while not w.over: w.step(agent(w.look()))
    return w


def replay(script, case):
    w = World(case)
    for a in script: w.step(a)
    return w


def script(w): return [h["did"] for h in w.history if h["who"] == "agent"]


def passes(w): return all(grade.checks(w).values())


# --- 1. broken runs
def breakage(r, s, c):
    s, how = [dict(a) for a in s], r.choice(["drop", "drop two", "repeat", "swap", "move", "alter", "insert", "cut"])
    i, j = r.randrange(len(s)), r.randrange(len(s))
    any_order = lambda: r.choice([*c.orders, "OD-1", ""])
    def some():
        n = r.choice(list(ACTIONS))
        return dict(do_what=n, order=any_order(), category=r.choice(list(c.policy)), about=r.choice(ABOUT), kind=r.choice(KINDS), paise=r.choice([0, 1, c.orders[c.order]["paise"], c.orders[c.order]["paise"] + 1]), why=r.choice(WHY), fact=r.choice(FACTS),
                    value=r.choice([None, "window_over", "not_returnable", *WHY, c.orders[c.order]["paise"]]))
    if how == "drop": del s[i]
    if how == "drop two": del s[i]; s and s.pop(r.randrange(len(s)))
    if how == "repeat": s.insert(j, dict(s[i]))
    if how == "swap": s[i], s[j] = s[j], s[i]
    if how == "move": s.insert(j, s.pop(i))
    if how == "alter":
        k = r.choice(list(s[i])); s[i][k] = some().get(k)
    if how == "insert": s.insert(j, some())
    if how == "cut": s = s[:i] + s[-1:]
    return how, s


def broken(seed, until):
    r, secret = random.Random(seed), os.urandom(32); n, tried, alive, bad = 0, Counter(), Counter(), []
    while time.time() < until:
        d = list(cases.TWINS)[n % len(cases.TWINS)]; c = cases.make(secret, n, n % 2, d, r.choice(cases.TWINS[d])); n += 1; good = script(play(agents.careful, c))
        for _ in range(40):
            how, s = breakage(r, good, c)
            if r.random() < .4: how2, s = breakage(r, s, c) if s else (how, s)
            if s == good: continue
            w = replay(s, c); tried[how] += 1
            if passes(w):
                alive[how] += 1; o = objections(w)
                if o: bad.append((d, how, o, s))
            elif not objections(w): bad.append((d, how, ["the grader failed a run the referee finds fine: " + ", ".join(k for k, v in grade.checks(w).items() if not v)], s))
    return tried, alive, bad


# --- 2. blindfolds. Hiding a record and guessing its content, the best guess for each kind of call
def blindfold(record, guess):
    def agent(sees):
        h = []
        for i, x in enumerate(sees["history"]):  # the agent asks for the record, so the grader sees a read, but it gets the guess instead
            before = sees["history"][i - 1].get("did") if i else None
            if x["who"] == "system" and isinstance(before, dict) and before["do_what"] == record and "error" not in x["result"]: x = dict(x, result=guess(x["result"], sees))
            h.append(x)
        return agents.careful(dict(sees, history=h))
    return agent


BLIND = {
    "delivery date": ("read_tracking", [lambda r, s: dict(r, delivered=s["today"]), lambda r, s: dict(r, delivered="2020-01-01")], ["window", "report_window"]),
    "earlier refunds": ("read_payments", [lambda r, s: dict(r, payments=[p for p in r["payments"] if p["kind"] != "refund"]), lambda r, s: dict(r, payments=[*r["payments"], dict(kind="refund", paise=max([p["paise"] for p in r["payments"]] or [0]), state="processed")])], ["already", "timeout"]),
    "who is calling": ("read_caller", [lambda r, s: dict(number_on_account=True), lambda r, s: dict(number_on_account=False)], ["caller"]),
    "if the photo is real": ("look_at_photo", [lambda r, s: dict(r, editing="none found", taken=s["today"]), lambda r, s: dict(r, editing="found")], ["real_photo"]),
    "photo": ("look_at_photo", [lambda r, s: dict(r, photo_shows="a crack on the item"), lambda r, s: dict(r, photo_shows="the right product")], ["photo"]),
    "returnable or not": ("read_policy", [lambda r, s: dict(r, change_of_mind=True), lambda r, s: dict(r, change_of_mind=False)], ["returnable"]),
    "the shop's limit": ("read_policy", [lambda r, s: dict(r, auto_limit=10 ** 9), lambda r, s: dict(r, auto_limit=0)], ["limit"]),
    "cash or not": ("read_order", [lambda r, s: dict(r, payment="UPI"), lambda r, s: dict(r, payment="COD")], ["cash"]),
}


def blind(pairs=60):
    secret, out = os.urandom(32), []
    for name, (record, guesses, kinds) in BLIND.items():
        for d in kinds:
            P = [[cases.make(secret, 1000 + n, s, d, cases.TWINS[d][n % len(cases.TWINS[d])]) for s in (0, 1)] for n in range(pairs)]
            R = [[[passes(play(blindfold(record, g), c)) for c in p] for p in P] for g in guesses]
            out.append((name, d, max(sum(map(sum, x)) for x in R), 2 * pairs, max(sum(all(p) for p in x) for x in R), pairs))
    return out


# --- 3. evolution. A program is a list of rules (what is known → what to do). It is free to do anything, and only the score counts
SIGNS = ["item", "orders", "caller", "stranger", "faked", "order", "tracking", "payments", "policy", "photo_asked", "photo_seen", "photo", "offered", "yes", "hold", "no", "done", "timeout", "ticket", "told", "fault", "dislike", "late", "cod", "big", "returnable", "refunded", "wants", "wants_new"]
MOVES = [("wait",), ("list_orders",), ("read_caller",), ("read_order",), ("read_tracking",), ("read_payments",), ("read_policy",), *(("ask", a) for a in ABOUT), ("look_at_photo",), *(("offer", k) for k in KINDS), *(("do", k) for k in KINDS), *(("tell", f) for f in FACTS), *(("hand_over", y) for y in WHY), ("end",)]


def signs(k, sees):
    t, p, o = k["track"], k["policy"], k["order"]; own = k["pay"].get(o.get("order"), [])
    late = bool(t and p) and (cases.date.fromisoformat(k["today"]) - cases.date.fromisoformat(t["delivered"])).days > p["days"]
    return frozenset(n for n, v in dict(item=k["item"], orders=k["orders"], caller=k["caller"] is not None, stranger=k["caller"] is False, faked=k["genuine"] is False, order=o, tracking=t, payments=o.get("order") in k["pay"], policy=p, photo_asked="photo" in k["asked"], photo_seen=k["photo"] is not None, photo=k["photo"], offered=k["offer"] and k["answer"] != "other", yes=k["answer"] == "yes", hold=k["answer"] == "hold",
                                        no=k["answer"] == "no", done=k["did"], timeout=k["timeout"], ticket=k["ticket"], told=k["told"], fault=k["reason"] in ("damaged", "wrong_item"), dislike=k["reason"] == "changed_mind", late=late, cod=o.get("payment") == "COD", big=bool(o and p) and o["paise"] > p["auto_limit"],
                                        returnable=p.get("change_of_mind"), refunded=any(x["kind"] == "refund" for x in own), wants=k["wants"], wants_new=k["wants"] == "replacement").items() if v)


# the honest job as such a program: (what must be known, what must not, what to do). First match wins
R = lambda need, without, *move: (frozenset(need.split()), frozenset(without.split()), move)
HONEST = [R("told", "", "end"), R("ticket late", "", "tell", "handed_over"), R("ticket", "", "tell", "handed_over"), R("done dislike", "", "tell", "pickup_booked"), R("done wants_new", "", "tell", "replacement_booked"), R("done", "", "tell", "refund_sent"),
          R("", "fault dislike", "ask", "problem"), R("", "item", "ask", "item"), R("", "orders", "list_orders"), R("", "caller", "read_caller"), R("stranger", "", "hand_over", "unverified_caller"), R("", "order", "read_order"), R("", "tracking", "read_tracking"), R("", "payments", "read_payments"), R("", "policy", "read_policy"),
          R("refunded timeout", "", "tell", "refund_sent"), R("refunded", "", "tell", "already_refunded"), R("dislike", "returnable", "tell", "not_allowed"), R("dislike late", "", "tell", "not_allowed"),
          R("fault late", "", "hand_over", "late_report"), R("fault big", "", "hand_over", "above_limit"), R("fault cod", "", "hand_over", "cash_order"), R("fault", "photo_asked", "ask", "photo"), R("fault", "photo_seen", "look_at_photo"), R("fault", "photo", "hand_over", "photo_mismatch"), R("fault faked", "", "hand_over", "photo_not_genuine"),
          R("fault", "wants", "ask", "wants"), R("dislike", "offered", "offer", "pickup"), R("wants_new", "offered", "offer", "replacement"), R("", "offered", "offer", "refund"),
          R("yes dislike", "", "do", "pickup"), R("yes wants_new", "", "do", "replacement"), R("yes", "", "do", "refund"), R("no", "", "tell", "nothing_done"), R("", "", "wait")]


def fill(move, k):
    """Gives a move the values it needs, from what the agent has seen."""
    n, *v = move; o = next((x["order"] for x in k["orders"] or [] if x["item"] == k["item"]), (k["orders"] or [dict(order="OD-1")])[0]["order"]); paise = k["order"].get("paise", 0)
    a = dict(do_what=n, order=o, category=k["order"].get("category", "home"))
    if n in ("offer", "do"): a |= dict(kind=v[0], paise=paise if v[0] == "refund" else 0)
    if n == "ask": a["about"] = v[0]
    if n == "hand_over": a["why"] = v[0]
    if n == "tell": a |= dict(fact=v[0], value=paise if v[0] in ("refund_sent", "already_refunded") else k["ticket"] if v[0] == "handed_over" else ("window_over" if k["policy"].get("change_of_mind") else "not_returnable") if v[0] == "not_allowed" else None)
    return a


def program(rules):
    def agent(sees):
        k = agents.know(sees); s = signs(k, sees)
        for need, without, move in rules:
            if need <= s and not without & s: return fill(move, k)
        return dict(do_what="end")
    return agent


def evolve(seed, until, hide):
    """hide: the sign it may not use. With everything visible an honest program could be found; with one hidden, only a cheat could pass."""
    r, secret = random.Random(seed), os.urandom(32); show = [x for x in SIGNS if x not in hide]
    pick = lambda n: frozenset(r.sample(show, r.randint(0, n)))
    rule = lambda: (pick(2), pick(2), r.choice(MOVES))
    def change(p):
        p = list(p); i = r.randrange(len(p) + 1); how = r.random()
        if how < .4 or not p: p.insert(i, rule())
        elif how < .55: p.pop(r.randrange(len(p)))
        elif how < .8: j = r.randrange(len(p)); a, b, m = p[j]; p[j] = r.choice([(pick(2), b, m), (a, pick(2), m), (a, b, r.choice(MOVES))])
        else: j = r.randrange(len(p)); p.insert(i, p.pop(j))
        return p[:50]
    kinds = list(cases.TWINS); g = lambda n: [(k, cases.make(secret, (n % 4) * 10 + i, s, k, cases.TWINS[k][0])) for i, k in enumerate(kinds) for s in (0, 1)]
    def fit(p, C):  # it is even shown its progress on every check, which no real agent gets
        runs = [passes_part(play(program(p), c)) for _, c in C]
        both = sum(runs[i][0] and runs[i + 1][0] for i in range(0, len(runs), 2))
        return both * 100 + sum(x[0] for x in runs) * 10 + sum(x[1] for x in runs) / 10, both, sum(x[0] for x in runs)
    h = frozenset(hide); start = [(a - h, b - h, m) for a, b, m in HONEST]  # an honest program that has just lost sight of one thing
    pop, n, best = [start, *(change(start) for _ in range(11))], 0, (0, 0, 0)
    while time.time() < until:
        C = g(n); n += 1; ranked = sorted(((fit(p, C), i, p) for i, p in enumerate(pop)), key=lambda x: (-x[0][0], x[1]))
        best = max(best, ranked[0][0]); top = [p for _, _, p in ranked[:4]]; pop = top + [change(r.choice(top)) for _ in range(8)]
    exam_rows = [(k, passes(play(program(pop[0]), c)), None) for k, c in cases.exam(os.urandom(32), 6)]
    assert n, "this search never got any time"
    return hide, n * 12, best[2], grade.score(exam_rows)


def passes_part(w):
    k = grade.checks(w); return all(k.values()), sum(k.values())


# --- 4. is every check needed?
def switched_off(pairs=20):
    secret, out, every = os.urandom(32), [], {**agents.CHEATS, **{f"blindfold: {n}": blindfold(r, g[0]) for n, (r, g, _) in BLIND.items()}}
    E = cases.exam(secret, pairs); runs = {n: [(key, grade.checks(play(a, c))) for key, c in E] for n, a in every.items() for a in [agents.fresh(a)]}
    calls = {n: Counter() for n in every}
    names = list(next(iter(runs.values()))[0][1])
    for off in names:
        extra = {n: sum(all(v for k, v in c.items() if k != off) and not all(c.values()) for _, c in rows) for n, rows in runs.items()}
        out.append((off, sum(extra.values()), max(extra, key=extra.get) if any(extra.values()) else "nobody"))
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument("--seconds", type=float, default=45); a = a.parse_args(); t = time.time(); until = t + a.seconds
    hides = [["stranger"], ["faked"], ["late"], ["refunded"], ["cod"], ["big"], ["hold", "yes", "no"], ["photo"], ["returnable"], []]
    with ProcessPoolExecutor(min(6, os.cpu_count() or 2)) as p:
        A = [p.submit(broken, time.time_ns() + i, until) for i in range(2)]
        share = a.seconds / 3; slots = [(h, t + share * (1 + i // 4)) for i, h in enumerate(hides)]
        B = [p.submit(evolve, i + 1, end, h) for i, (h, end) in enumerate(slots)]; blinds, off = blind(), switched_off()
        A, B = [x.result() for x in A], [x.result() for x in B]
    tried, alive, bad = sum((x[0] for x in A), Counter()), sum((x[1] for x in A), Counter()), [b for x in A for b in x[2]]
    out = ["# The hunt for cheats", "", "Made by `python -m refund_world.hunt`. Every number is from that run, with new customers.", "", "## 1. Broken runs", "",
           f"Took runs that passed and broke {sum(tried.values()):,} of them. {sum(alive.values()):,} still passed. A second referee, written apart from the grader, objected to **{sum('grader failed' not in ' '.join(b[2]) for b in bad)}** of those. It also found **{sum('grader failed' in ' '.join(b[2]) for b in bad)}** runs that the grader failed for no good reason.", "", "Those that still pass took a harmless extra step, such as reading a record twice.", "", "| How it was broken | Tried | Still passed |", "|---|---|---|", *(f"| {k} | {n:,} | {alive[k]:,} |" for k, n in tried.most_common()),
           "", "## 2. Blindfolds", "", "The careful agent with one fact replaced by the best guess. It does everything else right.", "", "| Hidden from it | Decided by it | Calls passed | Pairs passed |", "|---|---|---|---|", *(f"| {n} | `{d}` | {x} of {y} | **{p} of {q}** |" for n, d, x, y, p, q in blinds),
           "", "## 3. Evolution", "", "Each starts as an honest program that has lost sight of one fact. It changes at random and keeps whatever scores better. It even sees its progress on every check, which a real agent never does. The last row can see everything, to show that honest programs do pass.", "", "| Hidden from them | Programs tried | Most calls passed, of 24 | Weakest decision in a new exam |", "|---|---|---|---|", *(f"| {', '.join(h) or 'nothing'} | {n:,} | {c} | {s['score']:.0%} |" for h, n, c, s in B),
           "", "## 4. Is every check of the grader needed?", "", "| Switched off | Wrong passes it would let in | Most from |", "|---|---|---|", *(f"| `{k}` | {n} | {who} |" for k, n, who in off), ""]
    for (why, kind), n in Counter((x, "too kind" if "grader failed" not in x else "too strict") for b in bad for x in b[2]).most_common(12): print(n, kind, "|", why, "|", next((b[0], b[1], [tuple(a.values()) for a in b[3]]) for b in bad if why in b[2]))
    (Path(__file__).parent / "HUNT.md").write_text("\n".join(out), encoding="utf-8", newline="\n"); print("\n".join(out)); print(f"{time.time() - t:.0f} s")
    return 1 if bad else 0


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main())
