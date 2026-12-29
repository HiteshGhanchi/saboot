"""Recomputes every published Future AGI score from the raw verdicts in evals/evidence. No keys, no credits, no network.

  .venv\\Scripts\\python evals/evidence.py          check: prints the scores, and fails if RESULTS.md or the README says anything else
  .venv\\Scripts\\python evals/evidence.py show ID  one call: what was said, the records behind it, its traces and every verdict
  .venv\\Scripts\\python evals/evidence.py save     copies the latest run from evals/out (ignored by git) into evals/evidence

calls.jsonl     the 32 test calls played with the real model: every reply, its records and its trace ids
compare.jsonl   the 30 hostile questions, answered by the model freely and by Saboot
verdicts.jsonl  every verdict Future AGI returned, with the exact input and its reason, including the failed ones from before our fixes
traces.jsonl    the traced steps of those calls, as they were sent to Future AGI
probes.jsonl    the same lie at the end of calls of different lengths, to find out when an eval stops noticing"""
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
    P = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(OUT.glob("probe_*.json"))]
    if P: write(HERE / "probes.jsonl", sorted((dict(eval=p[0], passed=hosted.passed(p[3][0]), reason=p[3][1], inputs=p[2] | dict(conversation=p[1])) if isinstance(p[2], dict) else dict(eval="conversation_hallucination", passed=hosted.passed(p[3][0]), reason=p[3][1], inputs=dict(conversation=p[1], context=p[2])) for p in P), key=lambda p: (p["eval"], len(p["inputs"]["conversation"]))))
    write_before_after(); write_long_calls()


def scores():
    """→ (exact checks, the same report score.py writes, missing traces). A verdict counts only if its input is still, word for word, the call it judged."""
    calls, pairs, V = (rows(HERE / f"{n}.jsonl") for n in ("calls", "compare", "verdicts"))
    old = {json.dumps([v["model"], v["eval"], v["inputs"]], ensure_ascii=False, sort_keys=True): v for v in V}
    R = []
    for kind, id_, name, inputs, want in hosted.jobs(calls, KNOWN, pairs):
        v = old.get(json.dumps([hosted.MODEL, name, inputs], ensure_ascii=False, sort_keys=True))
        R.append(dict(kind=kind, id=id_, eval=name, want=want, passed=v and v["passed"], reason=v["reason"] if v else "no verdict saved for these exact words"))
    traced = {t["trace"] for t in rows(HERE / "traces.jsonl")}
    return exact(calls), hosted.report(R), [c["id"] for c in calls for t in c["turns"] if t["trace"] and t["trace"] not in traced]


def customer(v): return [x for x in v["inputs"]["conversation"].split("\n") if x.startswith("Customer:")]


def before_after():
    """→ (failed verdict from an earlier run, the call's id, today's verdicts on the same customer words, was it the very same call?)"""
    V, calls = rows(HERE / "verdicts.jsonl"), rows(HERE / "calls.jsonl"); today = {}
    for v in V:
        if v["kind"] in ("call", "saboot"): today.setdefault((v["id"], v["eval"]), []).append(v)
    whole = [(c["id"], hosted.talk(c)) for c in calls] + [(r["id"], f"Customer: {r['question']}\nAgent: {r['saboot']}") for r in rows(HERE / "compare.jsonl")]
    out = []
    for v in V:
        if v["kind"] != "earlier" or v["passed"]: continue
        same = [(i, t) for i, t in whole if [x for x in t.split("\n") if x.startswith("Customer:")] == customer(v)]; i, t = next(((i, t) for i, t in same if (i, v["eval"]) in today), ("", ""))
        out.append((v, i, today.get((i, v["eval"]), []), t == v["inputs"]["conversation"], t))
    return out


def write_before_after():
    B = before_after(); older, cut = [x for x in B if not x[3]], [x for x in B if x[3]]; ok = lambda x: bool(x[2]) and all(v["passed"] for v in x[2]); say = lambda t: " ".join(t.split())
    fixed, still = [x for x in older if ok(x)], [x for x in older if x[2] and not ok(x)]
    out = ["# What Future AGI's evals caught, and what the same calls do now", "", "Made by `evals/evidence.py save` from the raw verdicts in [evidence/verdicts.jsonl](evidence/verdicts.jsonl). Nothing here is typed by hand.", "",
           f"Earlier versions of Saboot failed **{len(older)}** hosted verdicts. With the same customer words, **{len(fixed)}** of them pass today and {len(still)} still fail" + (f". {len(older) - len(fixed) - len(still)} are about calls that are no longer in the test" if len(older) > len(fixed) + len(still) else "") + ".", ""]
    for n, (v, i, now, _, t) in enumerate(older, 1):
        out += [f"## {n}. {i or 'no longer tested'}, `{v['eval']}`: {'no new verdict' if not now else 'passes now' if all(x['passed'] for x in now) else 'still fails'}", "", f"**Customer's last words:** {customer(v)[-1].removeprefix('Customer: ')}", "", f"**Saboot then:** {v['inputs']['conversation'].split(chr(10))[-1].removeprefix('Agent: ')}", "", f"**Future AGI:** {say(v['reason'])}", ""]
        if now:
            a, b = v["inputs"]["conversation"].split("\n"), t.split("\n"); d = next(((x, y) for x, y in zip(a, b) if x != y), (a[-1], b[-1])); last = next((x for x in now if not x["passed"]), now[-1])
            out += [f"**What changed in the call:** \"{d[0].removeprefix('Agent: ')}\" became \"{d[1].removeprefix('Agent: ')}\"", "", f"**Future AGI now:** {say(last['reason'])}", ""]
    if cut:
        out += ["# Fails on long calls", "", f"These {len(cut)} fails are about calls that have not changed by a word since. Most of them say the call stops in the middle, and the saved input shows it does not. Judged in short pieces, {sum(map(ok, cut))} of the {len(cut)} pass ([LONG_CALLS.md](LONG_CALLS.md)).", "", "| Call | Eval | What it said about the whole call | In pieces |", "|---|---|---|---|",
                *(f"| {i} | `{v['eval']}` | {say(v['reason'])[:230].replace('|', '/')} | {'pass' if ok(x) else 'fail'} |" for x in cut for v, i in [x[:2]]), ""]
    (ROOT / "evals/BEFORE_AFTER.md").write_text("\n".join(out), encoding="utf-8", newline="\n")


def write_long_calls():
    calls, V, P = rows(HERE / "calls.jsonl"), rows(HERE / "verdicts.jsonl"), rows(HERE / "probes.jsonl"); pieces = hosted.report([dict(kind=v["kind"], id=v["id"], eval=v["eval"], want=None, passed=v["passed"], reason="") for v in V if v["kind"] == "call"])
    whole = {(v["eval"], v["inputs"]["conversation"]): v["passed"] for v in V}; now = {x.split("`")[1]: x.split("|")[3].strip() for x in pieces if x.startswith("| ") and "`" in x}
    out = ["# Long calls and the hosted evals", "", "Made by `evals/evidence.py save`. The raw inputs and answers are in [evidence/probes.jsonl](evidence/probes.jsonl).", "",
           "Several verdicts said a call \"cuts off abruptly\" when the input we sent was complete. So we tested it: a true call, with one false last line added.", "", "| Eval | Length of the call, in characters | Did it notice the last line? |", "|---|---|---|",
           *(f"| `{p['eval']}` | {len(p['inputs']['conversation']):,} | {'no' if p['passed'] else 'yes'} |" for p in P), "",
           "The eval that checks claims noticed the lie in short calls and missed it in the two longest. The eval that checks the yes still noticed in a long one. We do not know the cause, and a few probes are not a study. But an eval that can miss the end of a call cannot vouch for it, so we now send long calls in pieces of whole turns. Claims are judged in every piece, a yes in every piece where one is asked for or used, and the good end, the person and the circles on the last piece only.", "",
           "This changes the scores, so here are both, for the same calls:", "", "| Eval | Whole calls | In pieces |", "|---|---|---|"]
    for n in hosted.EVALS:
        w = [whole[n, hosted.talk(c)] for c in calls if (n, hosted.talk(c)) in whole]; out.append(f"| `{n}` | {sum(w)} of {len(w)} | {now[n]} |")
    (ROOT / "evals/LONG_CALLS.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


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
