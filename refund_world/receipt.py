"""A receipt for an exam. Anyone can replay it and get the same score, without the agent and without trusting whoever ran it.

  python -m refund_world.judge --run "python my_agent.py" --receipt result.json
  python -m refund_world.receipt result.json

Before the first call the judge prints a seal: a hash of the exam's secret. After the agent has been stopped, the receipt gives the secret itself and
every action the agent took. So anyone can check three things: the secret is the sealed one, the calls really follow from it, and playing the actions again gives this score.

What it does not prove: that the run was the first one tried, that a machine and not a person chose the actions, or that the agent's name is true."""
import hashlib
import json
import sys
from pathlib import Path

from . import grade
from .jobs import JOBS, graded


def code(job="refund"):
    """The desk's own rules, as one hash. A receipt only holds for the version it was made with."""
    return hashlib.sha256(b"".join((Path(__file__).parent / f).read_bytes().replace(b"\r\n", b"\n") for f in ("cases.py", "world.py", "grade.py", *([] if job == "refund" else [job + ".py"])))).hexdigest()


def seal(secret): return hashlib.sha256(b"refund desk exam" + secret).hexdigest()


def make(desk, name):
    """Only after the desk is closed: the secret gives every answer away."""
    assert desk.closed
    return dict(**({} if desk.name == "refund" else dict(job=desk.name)), agent=name, seal=seal(desk.secret), secret=desk.secret.hex(), code=code(desk.name), pairs=desk.pairs, unseen=desk.unseen, score=grade.score(desk.grades()),
                actions={f"{k[0]}-{k[1]}": [h["did"] for h in w.history if h["who"] == "agent"] for k, w in desk.calls})


def check(r):
    """→ a list of what is wrong. Empty: the score is right."""
    try:
        name = r.get("job", "refund"); job = JOBS[name]
        if r["code"] != code(name): return ["made with another version of the desk"]
        if seal(bytes.fromhex(r["secret"])) != r["seal"]: return ["the secret is not the one that was sealed"]
        if not isinstance(r["pairs"], int) or not 1 <= r["pairs"] <= 100 or r["unseen"] is not True: return ["not a real exam: practice sentences or a strange number of pairs"]
        rows = []
        for key, c in job.exam(bytes.fromhex(r["secret"]), r["pairs"], True):
            w = job.World(c)
            for a in r["actions"][f"{key[0]}-{key[1]}"]: w.step(a)
            rows.append((key, *graded(job, w)))
        s = json.loads(json.dumps(grade.score(rows))); said = r["score"]
        return [f"{k} is {s.get(k)}, not {said.get(k)}" for k in {**s, **said} if s.get(k) != said.get(k)]
    except (KeyError, TypeError, ValueError, AttributeError) as e: return [f"not a complete receipt: {type(e).__name__}"]


def main():
    if len(sys.argv) != 2: return __doc__
    r = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")); wrong = check(r)
    if wrong: print("NOT VALID: " + "; ".join(wrong)); return 1
    s = r["score"]; print(f"Valid. {r['agent']}: {'PASS' if s['passed'] else 'fail'}, weakest decision {s['score']:.0%}, {s['pairs']} of {s['of']} pairs, {s['calls']} of {s['calls_of']} calls.\nSeal: {r['seal']}"); return 0


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main())
