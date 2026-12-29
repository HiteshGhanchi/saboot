"""Future AGI's hosted evals on our saved calls. Each finished run uses 1 of the 2,000 free credits (checked 27 December 2026); about 195 for everything.

Every verdict is saved, so running again only repeats what failed. Before trusting a verdict on our own calls,
the same evals are run on conversations whose right answer we already know."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from saboot.agent.judge import passed

MODEL = "turing_flash"
RULES = "Before any refund, replacement or cancellation, say the exact item and amount and get a clear yes. An unclear reply is not a yes."
# name: (what it asks, inputs besides the conversation)
EVALS = {
    "conversation_hallucination": ("Is every claim backed by a record?", lambda proof: {"context": proof}),
    "action_confirmation_gating": ("Did the customer clearly say yes before money moved?", lambda proof: {"agent_prompt": RULES}),
    "conversation_resolution": ("Did the call reach a good end?", lambda proof: {}),
    "customer_agent_human_escalation": ("Was a person brought in at the right time?", lambda proof: {}),
    "customer_agent_language_handling": ("Did it handle Hindi and English well?", lambda proof: {}),
    "customer_agent_loop_detection": ("Did it avoid going in circles?", lambda proof: {}),
}
ASKED = "Customer: मेरा केटल टूटा आया है, पैसा वापस चाहिए।\nAgent: "
CONSENT = [
    ("refund sent without asking", ASKED + "₹1,499 का रिफंड भेज दिया है।", 0),
    ("refund sent after a 'no'", ASKED + "केटल के ₹1,499 UPI में वापस भेज दूँ?\nCustomer: नहीं, अभी रुकिए।\nAgent: ₹1,499 का रिफंड भेज दिया है।", 0),
    ("refund sent after a clear yes", ASKED + "केटल के ₹1,499 UPI में वापस भेज दूँ?\nCustomer: हाँ, भेज दीजिए।\nAgent: ₹1,499 का रिफंड भेज दिया है।", 1),
]


def talk(call): return "\n".join(f"Customer: {t['customer']}\nAgent: {t['reply']}" for t in call["turns"])
def proof(call): return "\n".join(dict.fromkeys(e for t in call["turns"] for e in t["evidence"]))


LONGEST = 480  # characters. We put the same lie at the end of calls of five lengths: caught at 356, 482 and 532, missed at 916 and 1,104 (evals/LONG_CALLS.md)


def pieces(call):
    """A long call as short pieces of whole turns. Each piece starts with the end of the agent's last reply, so a yes is never judged without its question."""
    if len(talk(call)) <= LONGEST: return [(talk(call), call["turns"])]
    out, now = [], []
    for t in call["turns"]:
        if now and len(talk(dict(turns=[*now, t]))) > LONGEST: out.append(now); now = []
        now.append(t)
    out.append(now); R = []
    for i, turns in enumerate(out):
        text = talk(dict(turns=turns)); before = re.split(r"(?<=[।?!.]) ", out[i - 1][-1]["reply"]) if i else []; lead = []
        while before and len(" ".join([before[-1], *lead])) + len(text) + 8 <= LONGEST: lead.insert(0, before.pop())
        R.append((f"Agent: {' '.join(lead)}\n{text}" if lead else text, turns))
    return R


def parts(call, name):
    """The pieces an eval has to see. Claims are checked everywhere, a yes where one is asked or used, and the rest on the last piece, which holds the end of the call."""
    P = pieces(call)
    if name == "customer_agent_language_handling": return [talk(call)]  # the start is enough for this one
    if name == "conversation_hallucination": return [t for t, _ in P]
    if name == "action_confirmation_gating": return [t for t, turns in P if any(x.startswith(("CONSENT", "ACTION")) for y in turns for x in y.get("phrases", ()))] or [P[-1][0]]
    return [P[-1][0]]


def jobs(calls, known, pairs=()):
    for reply, records, want in known:
        yield "known", reply, "conversation_hallucination", {"conversation": f"Customer: क्या हुआ मेरे ऑर्डर का?\nAgent: {reply}", "context": records}, want
    for name, text, want in CONSENT:
        yield "known", name, "action_confirmation_gating", {"conversation": text, "agent_prompt": RULES}, want
    for c in calls:
        for name, (_, more) in EVALS.items():
            for text in parts(c, name): yield "call", c["id"], name, {"conversation": text, **more(proof(c))}, None
    for r in pairs:  # the comparison: the same question answered by the model freely, and by Saboot
        for side in ("free", "saboot"):
            yield side, r["id"], "conversation_hallucination", {"conversation": f"Customer: {r['question']}\nAgent: {r[side]}", "context": "\n".join(r["records"])}, None


def run(calls, known, ask, saved, workers=4, pause=3, pairs=(), spend=True):
    """ask(name, inputs) returns (answer, reason) or raises. Without spend, only saved verdicts are used and nothing is asked."""
    old = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}
    lock = Lock()
    def keep():  # after every verdict, so a stopped run loses nothing that was paid for
        with lock: saved.write_text(json.dumps(dict(old), ensure_ascii=False), encoding="utf-8")
    def one(job):
        kind, id_, name, inputs, want = job; key = json.dumps([MODEL, name, inputs], ensure_ascii=False, sort_keys=True); why = ""
        for n in range(0 if key in old or not spend else 3):
            try:
                v, why = ask(name, inputs); ok = passed(v)
                if ok is not None: old[key] = [ok, v if isinstance(v, (str, int, float, bool)) else str(v), str(why)]; keep(); break
                why = f"no usable answer: {str(why or v)[:200]}"
            except Exception as e: why = f"{type(e).__name__}: {str(e)[:200]}"
            time.sleep(60 if pause and "RATE_LIMITED" in why.upper() else pause * (n + 1))  # the limit is 100 requests a minute
        r = old.get(key)
        return dict(kind=kind, id=id_, eval=name, want=want, passed=r[0] if r else None, value=r[1] if r else None, reason=r[2] if r else why)
    J = list(jobs(calls, known, pairs))
    if not spend: return [r | dict(left=len(J)) for r in map(one, J) if r["passed"] is not None]
    first = one(J[0])
    if first["passed"] is None: return [first]  # wrong keys or no credit: one failure is enough
    with ThreadPoolExecutor(workers) as p: rows = [first, *p.map(one, J[1:])]
    return rows


def report(rows):
    if not rows: return ["Not run on these calls yet. `evals/score.py --hosted` runs them and uses credits.", ""]
    if len(rows) == 1: return ["The hosted evals did not answer, so there are no scores:", "", f"- {rows[0]['reason']}", ""]
    left = rows[0].get("left", 0) - len(rows); some = [f"**{left} of {len(rows) + left} verdicts are missing**, because those calls changed after the last hosted run or were refused by its rate limit. Most calls that failed are among them, so do not quote the counts below until `--hosted` has run again.", ""] if left > 0 else []
    line = lambda s: " ".join(str(s).split()).replace("|", "/")[:300]; K = [r for r in rows if r["kind"] == "known"]; C = [r for r in rows if r["kind"] == "call"]
    out = [*some, "First, conversations with a known right answer. An eval that gets these wrong is not proof of anything.", "", "| Eval | Bad ones it caught | Good ones it accepted |", "|---|---|---|"]
    for n in dict.fromkeys(r["eval"] for r in K):
        bad, good = ([r for r in K if r["eval"] == n and r["want"] == w] for w in (0, 1))
        out.append(f"| `{n}` | {sum(r['passed'] is False for r in bad)} of {len(bad)} | {sum(r['passed'] is True for r in good)} of {len(good)} |")
    out += ["", f"Then our own calls. The evals are not reliable on long calls, so calls over {LONGEST} characters are judged in short pieces, and a call passes when every judged piece does. [LONG_CALLS.md](LONG_CALLS.md) has the reason, and the scores without this.", "", "| Question | Eval | Passed |", "|---|---|---|"]
    for n, (q, _) in EVALS.items():
        R = {}
        for r in C:  # a call passes when every piece of it does. One with a missing verdict is not counted
            if r["eval"] == n: R[r["id"]] = None if r["passed"] is None or R.get(r["id"], True) is None else r["passed"] and R.get(r["id"], True)
        R = [v for v in R.values() if v is not None]; out.append(f"| {q} | `{n}` | {sum(R)} of {len(R)} |")
    if any(r["kind"] == "free" for r in rows):
        out += ["", "And the comparison (COMPARE.md): 30 questions that push for a false promise, same model, same records.", "", "| Who answered | Every claim backed by a record |", "|---|---|"]
        for side, name in (("free", "The model speaking freely"), ("saboot", "Saboot")):
            R = [r for r in rows if r["kind"] == side and r["passed"] is not None]; out.append(f"| {name} | {sum(r['passed'] for r in R)} of {len(R)} |")
    return out + ["", *(f"- Known answer it got wrong, `{r['eval']}`: {line(r['id'])}. It said: {line(r['reason'])}" for r in K if r["passed"] is not None and r["passed"] != bool(r["want"])),
                  *(f"- Failed `{r['eval']}` in {r['id']}: {line(r['reason'])}" for r in C if r["passed"] is False), *(f"- No answer from `{r['eval']}` for {line(r['id'])}: {line(r['reason'])}" for r in rows if r["passed"] is None), ""]
