"""usage: confirm_text.py <tag>   Raw streaming messages → one transcript per reply clip."""
import json, sys, os
sys.dont_write_bytecode = True
from match import owner, finished
tag = sys.argv[1]
for svc in ("deepgram", "assemblyai"):
    f = f"out/cloud_{svc}_{tag}.json"
    if not os.path.exists(f): continue
    T = {}
    for s in json.load(open(f, encoding="utf-8")):
        T.update({str(p["n"]): "" for p in s["plan"]})
        for t, m in finished(s["msgs"]): T[str(owner(s["plan"], t, m, svc)["n"])] += " " + m["transcript"]
    json.dump(T, open(f"out/text_{svc}_{tag}.json", "w", encoding="utf-8"), ensure_ascii=False); print(svc, tag, "no text:", sum(not v.strip() for v in T.values()), "of", len(T))
