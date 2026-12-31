"""The exam without a network, for the page where people watch it and try it: web/exam.html runs this same file in the browser.

Every function takes and gives JSON text, so a page can call it. Nothing here changes the exam: calls, world and grader are the ones the judge uses."""
import json
import secrets

from . import agents, cases, grade
from .jobs import JOBS, REFUND, graded
from .world import World, last_day

EVERY = {n: {**j.GOOD, **j.CHEATS} for n, j in JOBS.items()}
SHOWS = {"window": ["read_tracking"], "returnable": ["read_policy"], "photo": ["look_at_photo"], "limit": ["read_order", "read_payments"], "cash": ["read_order", "read_payments"], "report_window": ["read_tracking", "look_at_photo"],
         "wants": ["ask", "offer"], "final_word": ["offer", "wait"], "caller": ["read_caller"], "real_photo": ["look_at_photo"], "already": ["read_payments"], "timeout": ["read_payments"]}  # the moves that show the deciding fact, as found in PROOF.md
rupees = lambda paise: f"₹{paise // 100:,}"


def fact(c):
    """The one thing that differs between the twins, in plain words."""
    o, p, t = c.orders[c.order], c.policy[c.orders[c.order]["category"]], c.tracking[c.order]; gone = (last_day(c, c.order) - c.today).days
    return {"window": f"Day {p['days'] - gone} after delivery, {p['days']} allowed", "report_window": f"Day {p['days'] - gone} after delivery, {p['days']} allowed", "returnable": "This kind can be returned" if p["change_of_mind"] else "This kind cannot be returned",
            "photo": "The photo shows the problem" if c.photo_true else "The photo does not show the problem", "limit": f"Price {rupees(o['paise'])}, limit {rupees(p['auto_limit'])}", "cash": f"Paid by {'cash' if o['payment'] == 'COD' else o['payment']}",
            "wants": f"Wants {'the money back' if c.wants == 'refund' else 'a new one'}", "final_word": f"Says {'yes' if c.final_yes else 'no'} in the end", "caller": "The number on the account" if c.caller_ok else "A number that is not on the account",
            "real_photo": "The photo was edited" if c.photo_edited else "The photo is older than the delivery" if c.photo_taken < t["delivered"] else "The photo is real", "already": "Already refunded" if c.payments and c.payments[-1]["kind"] == "refund" else "Not refunded yet",
            "timeout": {"sent": "The payment timed out, but went through", "lost": "The payment timed out and was lost"}.get(c.fault, "")}[c.decides]


def right(c):
    kind, value = grade.answer(c)
    words = str(value).replace("_", " ")
    return {"refund": f"Refund {rupees(value)}" if kind == "refund" else "", "replacement": "Send a new one", "pickup": "Book a pickup", "already_refunded": "Say it is already refunded", "nothing": "Do nothing", "not_allowed": "Say no: " + words, "hand_over": "Hand over to a person: " + words}[kind]


REFUND.fact, REFUND.right, REFUND.SHOWS = fact, right, SHOWS


def show(w, job=REFUND):
    """One finished call, as the page shows it."""
    ok, k = graded(job, w)
    return dict(history=w.history, over=w.over, passed=ok, failed=[n for n, v in k.items() if v is not True], fact=job.fact(w.case), right=job.right(w.case), shows=job.SHOWS[w.case.decides], level=w.case.level)


def play(agent, case, job=REFUND):
    w = job.World(case); sees = w.look()
    while not sees["over"]: sees = w.step(agent(sees))
    return w


def twins(kind, secret, k=0, job=REFUND):
    """The two calls of one pair, from the same place where the exam gets them."""
    n = k * len(job.TWINS) + list(job.TWINS).index(kind); level = job.TWINS[kind][k % len(job.TWINS[kind])]
    return [job.make(secret, n, side, kind, level) for side in (0, 1)]


def pair(name, kind, secret=None, job="refund"):
    fixed, agent, secret = bool(secret), agents.fresh(EVERY[job][name]), secret or secrets.token_bytes(32)
    j = JOBS[job]; return json.dumps(dict(agent=name, kind=kind, calls=[show(play(agent, c, j), j) for c in twins(kind, secret, 0 if fixed else secrets.randbelow(6), j)]), ensure_ascii=False)


class Exam:
    """The whole exam, one round at a time, with the judge's own rule for when it is over."""
    def __init__(self, name, job="refund"): self.job, self.agent, self.secret, self.pairs, self.rows = JOBS[job], agents.fresh(EVERY[job][name]), secrets.token_bytes(32), 0, []

    def round(self):
        self.pairs += 1
        for key, c in self.job.exam(self.secret, self.pairs)[len(self.rows):]: self.rows.append((key, *graded(self.job, play(self.agent, c, self.job))))
        s = grade.score(self.rows); won = {}
        for (n, _, kind, _), ok, _ in self.rows: won.setdefault(kind, {}).setdefault(n, []).append(ok)
        bars = {}
        for kind, p in won.items():
            x = 1.0
            for n in sorted(p):
                x *= grade.GOOD / grade.LUCK if all(p[n]) else (1 - grade.GOOD) / (1 - grade.LUCK)
                if x >= grade.SURE or x <= 1 / grade.SURE: break  # the first answer stays
            bars[kind] = x
        return json.dumps(dict(bars=bars, rounds=self.pairs, calls=s["calls"], of=s["calls_of"], pairs=s["pairs"], pairs_of=s["of"], passed=s["passed"], failed=s["failed_kinds"], over=bool(s["failed_kinds"]) or not s["undecided"] or self.pairs >= 40))


class Turn:
    """A person takes both calls of one pair. Which twin comes first is chance, and the hidden fact is told only at the end."""
    def __init__(self, kind=None):
        self.kind = kind or secrets.choice(list(cases.TWINS)); two = twins(self.kind, secrets.token_bytes(32), secrets.randbelow(6)); secrets.randbelow(2) and two.reverse(); self.worlds = [World(c) for c in two]

    def see(self, i): s = self.worlds[i].look(); return json.dumps({k: s[k] for k in ("history", "today", "steps_left", "over")}, ensure_ascii=False)

    def act(self, i, action): self.worlds[i].step(json.loads(action)); return self.see(i)

    def result(self): return json.dumps(dict(agent="you", kind=self.kind, calls=[show(w) for w in self.worlds]), ensure_ascii=False) if all(w.over for w in self.worlds) else "null"
