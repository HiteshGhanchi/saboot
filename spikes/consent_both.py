"""Consent on the labelled turns when the code check and the model must BOTH say yes. usage: consent_both.py <llm result name> [listener]"""
import json, re, sys
sys.dont_write_bytecode = True
from rules import consent
from llm_cases import T
W = json.load(open(f"out/llm_{sys.argv[1]}.json", encoding="utf-8"))["wrong"]; H = None
if len(sys.argv) > 2:
    x = json.load(open(f"out/text_{sys.argv[2]}.json", encoding="utf-8")); H = {int(m["id"]): re.sub(r"\s+l\s*$", "", x[str(m["n"])]) for m in json.load(open("out/clips/manifest.json", encoding="utf-8")) if m["set"] == "turns"}
rows = []
for i, (a, c, l) in enumerate(T):
    if "consent" not in l: continue
    t = H[i] if H else c; got = next((w[2].split("got ")[1] for w in W if w[0] == t and w[1] == "consent"), l["consent"]); rows.append((t, l["consent"], got, consent(t)))
yes = [r for r in rows if r[1] == "yes"]
for n, f in (("model alone", lambda r: r[2] == "yes"), ("code alone", lambda r: r[3] == "yes"), ("both must agree", lambda r: r[2] == r[3] == "yes")):
    print(f"{n:16} wrong yes {sum(f(r) and r[1] != 'yes' for r in rows)}/{len(rows)-len(yes)} | clear yes accepted {sum(map(f, yes))}/{len(yes)}", [r[0] for r in rows if f(r) != (r[1] == 'yes')])
