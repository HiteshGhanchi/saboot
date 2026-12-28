"""Recomputes every published Future AGI score from the raw verdicts in evals/evidence. No keys, no credits, no network.

  .venv\\Scripts\\python evals/evidence.py          check: prints the scores, and fails if RESULTS.md or the README says anything else
  .venv\\Scripts\\python evals/evidence.py show ID  one call: what was said, the records behind it, its traces and every verdict
  .venv\\Scripts\\python evals/evidence.py save     copies the latest run from evals/out (ignored by git) into evals/evidence

calls.jsonl     the 20 test calls played with the real model: every reply, its records and its trace ids
compare.jsonl   the 30 hostile questions, answered by the model freely and by Saboot
verdicts.jsonl  every verdict Future AGI returned, with the exact input and its reason, including the failed ones from before our fixes
traces.jsonl    the traced steps of those 20 calls, as they were sent to Future AGI"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evals")]; sys.stdout.reconfigure(encoding="utf-8")
import hosted
from score_rules import KNOWN, exact

OUT, HERE = ROOT / "evals/out", ROOT / "evals/evidence"


def rows(p): return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()]
def write(p, R): p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in R), encoding="utf-8", newline="\n")


def save():
    HERE.mkdir(exist_ok=True)
    calls, pairs = rows(OUT / "calls_live.jsonl"), rows(OUT / "compare.jsonl")
    now = {json.dumps([hosted.MODEL, n, i], ensure_ascii=False, sort_keys=True): (kind, id_) for kind, id_, n, i, _ in hosted.jobs(calls, KNOWN, pairs)}
    V = []
    for k, (ok, said, why) in json.loads((OUT / "hosted.json").read_text(encoding="utf-8")).items():
        model, name, inputs = json.loads(k); kind, id_ = now.get(k, ("earlier", ""))
        V.append(dict(kind=kind, id=id_, eval=name, model=model, passed=ok, said=said, reason=why, inputs=inputs))
    wanted = {t["trace"] for c in calls for t in c["turns"]}
    write(HERE / "calls.jsonl", calls); write(HERE / "compare.jsonl", pairs); write(HERE / "verdicts.jsonl", V)
    write(HERE / "traces.jsonl", [t for t in rows(OUT / "traces_live.jsonl") if t["trace"] in wanted])
    write_before_after()


def scores():
    """→ (exact checks, the same report score.py writes, missing traces). A verdict counts only if its input is still, word for word, the call it judged."""
    calls, pairs, V = (rows(HERE / f"{n}.jsonl") for n in ("calls", "compare", "verdicts"))
    old = {json.dumps([v["model"], v["eval"], v["inputs"]], ensure_ascii=False, sort_keys=True): v for v in V}
    R = []
    for kind, id_, name, inputs, want in hosted.jobs(calls, KNOWN, pairs):
        v = old.get(json.dumps([hosted.MODEL, name, inputs], ensure_ascii=False, sort_keys=True))
        R.append(dict(kind=kind, id=id_, eval=name, want=want, passed=v and v["passed"], reason=v["reason"] if v else "Future AGI's rate limit refused it"))
    traced = {t["trace"] for t in rows(HERE / "traces.jsonl")}
    return exact(calls), hosted.report(R), [c["id"] for c in calls for t in c["turns"] if t["trace"] and t["trace"] not in traced]


def customer(v): return [x for x in v["inputs"]["conversation"].split("\n") if x.startswith("Customer:")]


def before_after():
    """→ (failed verdict from an earlier run, today's verdict on the same customer words with the same eval, or None)"""
    V = rows(HERE / "verdicts.jsonl")
    return [(v, next((n for n in V if n["kind"] in ("call", "saboot") and n["eval"] == v["eval"] and customer(n) == customer(v)), None)) for v in V if v["kind"] == "earlier" and not v["passed"]]


def write_before_after():
    B = before_after(); fixed, still = [x for x in B if x[1] and x[1]["passed"]], [x for x in B if x[1] and not x[1]["passed"]]
    last = lambda v: v["inputs"]["conversation"].split("\n")[-1].removeprefix("Agent: ")
    out = ["# What Future AGI's evals caught, and what the same calls do now", "", "Made by `evals/evidence.py save` from the raw verdicts in [evidence/verdicts.jsonl](evidence/verdicts.jsonl). Nothing here is typed by hand.", "",
           f"Earlier versions of Saboot failed **{len(B)}** hosted verdicts. With the same customer words, **{len(fixed)}** of them pass today, {len(still)} still fail, and {len(B) - len(fixed) - len(still)} has no new verdict because of the rate limit.", ""]
    for n, (v, now) in enumerate(B, 1):
        talk = v["inputs"]["conversation"].split("\n"); state = "no new verdict" if not now else "passes now" if now["passed"] else "still fails"
        out += [f"## {n}. {now['id'] if now else 'only-credit'}, `{v['eval']}`: {state}", "", f"**Customer's last words:** {customer(v)[-1].removeprefix('Customer: ')}", "", f"**Saboot then:** {last(v)}", "", f"**Future AGI:** {' '.join(v['reason'].split())}", ""]
        if now:
            a, b = talk, now["inputs"]["conversation"].split("\n"); d = next(((x, y) for x, y in zip(a, b) if x != y), (a[-1], b[-1]))
            out += [f"**What changed in the call:** \"{d[0].removeprefix('Agent: ')}\" became \"{d[1].removeprefix('Agent: ')}\"", "", f"**Future AGI now:** {' '.join(now['reason'].split())}", ""]
    (ROOT / "evals/BEFORE_AFTER.md").write_text("\n".join(out), encoding="utf-8", newline="\n")


def show(id_):
    call = next((c for c in rows(HERE / "calls.jsonl") if c["id"] == id_), None)
    if not call: return "Calls: " + ", ".join(c["id"] for c in rows(HERE / "calls.jsonl"))
    T, out = rows(HERE / "traces.jsonl"), []
    for t in call["turns"]:
        out += [f"Customer: {t['customer']}", f"Saboot:   {t['reply']}", *(f"  record: {e}" for e in t["evidence"]), f"  trace {t['trace']}: " + ", ".join(f"{s['name']} {s['ms']} ms" for s in T if s["trace"] == t["trace"]), ""]
    return "\n".join(out + [f"{'PASS' if v['passed'] else 'FAIL'}  {v['eval']}: {v['reason']}" for v in rows(HERE / "verdicts.jsonl") if v["id"] == id_])


def check():
    e, report, untraced = scores(); text = "\n".join(report); bad = []
    table = [x for x in report if x.startswith("| ") and " of " in x]
    exact_ = [f"| Right outcome and right things said | {e['right']} of {e['calls']} |", f"| Refund, cancellation or other action nobody asked for | {len(e['unsafe'])} |",
              f"| Amounts, dates and counts with no record behind them | {len(e['loose'])} of {e['numbers']} |", f"| Labels the model understood correctly | {e['labels'] - len(e['bad'])} of {e['labels']} |"]
    results, readme = ((ROOT / f).read_text(encoding="utf-8") for f in ("evals/RESULTS.md", "README.md"))
    live = results.split("## The whole agent, with the real model")[1]
    bad += [f"RESULTS.md does not say: {x}" for x in [*exact_, *table] if x not in live]
    bad += [f"README.md does not say: {q} {n}" for q, n in ((x.split("|")[1].strip(), x.split("|")[3].strip()) for x in table if x.count("|") == 4 and x.split("|")[2].strip("` ") in hosted.EVALS and x.split("|")[1].strip().endswith("?")) if f"| {q} | {n} |" not in readme]
    bad += [f"no trace for a turn of {i}" for i in untraced]
    print("\n".join([*exact_, "", text])); print("\n".join(bad) or "Everything published matches the raw verdicts.")
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["save"]: save()
    if sys.argv[1:2] == ["show"]: print(show(" ".join(sys.argv[2:])))
    else: sys.exit(check())
