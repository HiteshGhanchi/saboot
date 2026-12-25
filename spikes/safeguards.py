"""usage: safeguards.py <llm result name> [listener second_listener]   Consent and danger with every safeguard, from the raw answers."""
import json, re, sys
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from rules import consent, danger, words
from llm_cases import T
A = [json.loads(l) for l in open(f"out/llm_{sys.argv[1]}.raw.jsonl", encoding="utf-8")]; A = {r.get("i", k): r for k, r in enumerate(A)}
need = {i for i, t in enumerate(T) if {"consent", "danger"} & set(t[2])}; assert need <= set(A), f"missing answers: {sorted(need - set(A))}"
M = {int(m["id"]): str(m["n"]) for m in json.load(open("out/clips/manifest.json", encoding="utf-8")) if m["set"] == "turns"}
two = json.load(open(f"out/text_{sys.argv[3]}.json", encoding="utf-8")) if len(sys.argv) > 3 else None
def table(kind, checks, want):
    rows = [(i, A[i], l) for i, (_, _, l) in enumerate(T) if kind in l]; pos = [x for x in rows if x[2][kind] == want]
    for n, f in checks:
        w = [r["turn"] for i, r, l in rows if f(i, r) and l[kind] != want]; m = [r["turn"] for i, r, l in pos if not f(i, r)]
        print(f"{kind:8}{n:34} wrong {len(w)}/{len(rows)-len(pos)} caught {len(pos)-len(m)}/{len(pos)}  {'WRONG ' + str(w) if w else ''} {'MISSED ' + str(m) if m else ''}")
llm = lambda i, r: r["consent"] == "yes"; both = lambda i, r: llm(i, r) and consent(r["turn"]) == "yes"
c = [("model alone", llm), ("model + code", both)]
if two: c.append(("model + code + second listener", lambda i, r: both(i, r) and (len(set(words(r["turn"]))) > 1 or consent(two[M[i]]) == "yes")))
table("consent", c, "yes")
table("danger", [("model alone", lambda i, r: r["danger"]), ("model or word list", lambda i, r: r["danger"] or danger(r["turn"]))], True)
