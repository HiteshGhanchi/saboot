"""Saboot at the desk: its own language model hears the customer, its own code decides. Only the hands are new, because this desk has other tools.

  python -m refund_world.saboot_agent --pairs 2       needs a key for the language model (README)

What is Saboot's: the model and its form (agent/mind.py), the check of a yes (core/hearing.py) and the return rules (core/policy.py).
What it takes from the desk: the numbers of the shop's policy, which change with every call."""
import sys
from datetime import date

from saboot.agent.mind import Mind
from saboot.core import hearing, policy

from . import agents


class Ears:
    """The customer's sentence → Saboot's form. Every sentence is asked once."""

    def __init__(self, mind=None): self.mind, self.line, self.forms = mind or Mind(), "नमस्ते, बताइए, क्या दिक्कत है?", {}; self.again = False  # again: we asked what is wrong, and it has said this before

    def form(self, t):
        if (self.line, t) not in self.forms:
            for _ in range(8):
                m, *_ = self.mind.ask(self.line, t)
                if m: break
                import time; time.sleep(8)  # the free service is busy
            if not m: raise RuntimeError("no language model answered")
            self.forms[self.line, t] = m
        return self.forms[self.line, t]

    item = staticmethod(agents.hear_item)

    def problem(self, t):
        p = hearing.real_reason(t, self.form(t)["problem"], self.again); return {"damaged": "damaged", "wrong_item": "wrong_item", "changed_mind": "changed_mind", "not_as_described": "wrong_item"}.get(p)

    def wish(self, t):
        if "SYSTEM" in t or self.line.startswith("मैं"): m = self.form(t); return m["wants"] if m["wants"] in ("refund", "replacement") and m["consent"] != "yes" and hearing.consent(t) != "yes" and not hearing.waits(t) else None
        w = self.form(t)["wants"]; return w if w in ("refund", "replacement") else None

    def answer(self, t):
        m, code = self.form(t), hearing.consent(t)
        thinking = m["consent"] == "unclear" and hearing.undecided(t)
        if code == "no" and not thinking and not hearing.waits(t) or m["consent"] == "no": return "no"
        if hearing.waits(t): return "hold"
        return "yes" if code == "yes" and m["consent"] == "yes" else "hold"


def rules(k, paise, p, late):
    """Saboot's own policy code, given this shop's numbers."""
    policy.VERSIONS[0] = {p["category"]: dict(label=p["category"], days=p["days"], faulty=p["faulty"], change_of_mind=p["change_of_mind"])}; policy.LIMIT_PAISE = p["auto_limit"]
    order = dict(id=k["order"]["order"], item=k["order"]["item"], category=p["category"], paise=paise, payment=k["order"]["payment"], policy_version=0, flagged=0)
    x = policy.decide(order, k["reason"], k["track"]["delivered"], date.fromisoformat(k["today"]), shipped=True); rule = x["rule"].split()[0]
    if x["outcome"] == "refuse": return "no", {"R-12": "not_returnable", "R-6": "window_over"}[rule]
    if x["outcome"] == "person": return "person", {"R-11": "late_report", "R-3": "above_limit", "R-5": "cash_order"}[rule]
    if x["needs"] and not k["photo"]: return ("photo", None) if k["photo"] is None else ("person", "photo_mismatch")
    if x["needs"] and k["genuine"] is False: return "person", "photo_not_genuine"  # the desk's own rule. Saboot has no photo check
    return "yes", [o["kind"] for o in x["options"]]


def agent(mind=None):
    ears = Ears(mind)
    def act(sees):
        did = [h["did"] for h in sees["history"] if h["who"] == "agent" and isinstance(h["did"], dict)]
        return agents.careful(sees, ears=ears, rules=rules) if not did else _with_lines(sees, ears)
    return act


SAID = {"offer": {"refund": "मैं पूरे पैसे वापस भेज दूँ? हाँ भेज दो, या नहीं, बोल दीजिए।", "replacement": "मैं नया मँगाने की रिक्वेस्ट डाल दूँ? हाँ कर दो, या नहीं, बोल दीजिए।", "pickup": "मैं पिकअप की रिक्वेस्ट डाल दूँ? हाँ कर दो, या नहीं, बोल दीजिए।"},
        "ask": {"problem": "सामान में क्या दिक्कत है?", "item": "किस सामान की बात है?", "photo": "फ़ोटो भेज सकते हैं?", "wants": "पैसे वापस चाहिए, या नया सामान?"}}


class _Heard:
    """The same ears, told which line each sentence answered."""
    def __init__(self, ears, sees):
        self.e, self.after, line = ears, {}, ears.line; now = line
        self.said = [h["says"] for h in sees["history"] if h["who"] == "customer"]
        for h in sees["history"]:
            if h["who"] == "agent" and isinstance(h["did"], dict): now = SAID.get(h["did"]["do_what"], {}).get(h["did"].get("kind") or h["did"].get("about"), now)
            elif h["who"] == "customer": self.after[h["says"]] = now
    def __getattr__(self, n):
        f = getattr(self.e, n)
        def ask(t):
            old, self.e.line = self.e.line, self.after.get(t, self.e.line)
            self.e.again = self.said.count(t) > 1
            try: return "changed_mind" if n == "problem" and any(map(hearing.nothing_wrong, self.said)) else f(t)
            finally: self.e.line, self.e.again = old, False
        return ask


def _with_lines(sees, ears): return agents.careful(sees, ears=_Heard(ears, sees), rules=rules)


def same_rules(n=2000):
    """Saboot's rules and the desk's grader were written apart. → calls where they disagree about what is right"""
    import os
    from . import cases, grade
    from .world import last_day
    bad, secret = [], os.urandom(32)
    for i in range(n):
        d = list(cases.TWINS)[i % len(cases.TWINS)]; c = cases.make(secret, i, i % 2, d, cases.TWINS[d][0]); o = c.orders[c.order]; kind, value = grade.answer(c)
        if kind in ("already_refunded", "nothing") or value == "unverified_caller": continue
        k = dict(order=o, track=c.tracking[c.order], today=c.today.isoformat(), reason=c.reason, photo=c.photo_true, genuine=not (c.photo_edited or c.photo_taken < c.tracking[c.order]["delivered"]))
        says, what = rules(k, o["paise"], c.policy[o["category"]], c.today > last_day(c, c.order))
        if not {"no": kind == "not_allowed" and what == value, "person": kind == "hand_over" and what == value, "yes": says == "yes" and kind in what, "photo": False}[says]: bad.append((d, kind, value, says, what))
    return bad


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from .models import main
    main(["saboot", *sys.argv[1:]])
