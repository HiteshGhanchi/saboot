"""Score every listener on the same clips.  usage: python score.py [names...]   e.g. deepgram assemblyai maya srota nemotron
Meaning first: did the words that change the outcome (amounts, dates, yes/no) survive? Word error is a rough, script-independent comparison."""
import json, os, sys, glob, statistics as st
sys.dont_write_bytecode = True
from common import wer, has
from cases import ALL
from match import owner, finished
H = os.path.dirname(os.path.abspath(__file__)); O = f"{H}/out"; M = {m["n"]: m for m in json.load(open(f"{O}/clips/manifest.json", encoding="utf-8"))}; K = {i: (g, bad) for i, _, g, bad in ALL}
def cloud(svc):
    """→ {clip: text}, {clip: seconds from the end of speech to the end-of-turn message}, {pause clip: turn ended inside the hesitation?}"""
    txt, lat, cut = {n: "" for n in M}, {}, {}
    for s in json.load(open(f"{O}/cloud_{svc}.json", encoding="utf-8")):
        plan = s["plan"]; ends = {}
        for t, m in finished(s["msgs"]): p = owner(plan, t, m, svc); txt[p["n"]] += " " + m["transcript"]; ends.setdefault(p["n"], []).append(t)
        for p in plan:
            e = ends.get(p["n"], []); c = M[p["n"]]
            after = [t for t in e if t >= p["end"]-.25]
            if after: lat[p["n"]] = after[0]-p["end"]
            if c["set"] == "pause": cut[p["n"]] = any(p["start"]+c["pause_start"] < t < p["start"]+c["pause_end"]+.35 for t in e)
    lost = [n for n in M if not txt[n].strip()]; print(f"\n[{svc}] clips with no text: {len(lost)}", [(M[n]["set"], M[n]["id"], M[n]["voice"]) for n in lost][:8])
    return txt, lat, cut
def local(name): R = json.load(open(f"{O}/asr_{name}.json", encoding="utf-8")); return {r["n"]: r["hyp"] for r in R}, {r["n"]: r["ms"]/1000 for r in R if r["ms"]}, {}
names = sys.argv[1:] or [n for n in ("deepgram", "assemblyai") if os.path.exists(f"{O}/cloud_{n}.json")] + [os.path.basename(f)[4:-5] for f in sorted(glob.glob(f"{O}/asr_*.json"))]
out = {}
for n in names:
    T, L, C = cloud(n) if n in ("deepgram", "assemblyai") else local(n); r = {}; print(f"\n=== {n}")
    for s in ("real", "bench", "noisy", "cases", "turns"):
        q = [i for i in T if M[i]["set"] == s]; e = [wer(M[i]["text"], T[i]) for i in q]; r[s] = round(100*sum(x for x, _ in e)/sum(y for _, y in e), 1); print(f"  {s:6} n={len(q):3} word error {r[s]:5.1f}%   empty {sum(not T[i].strip() for i in q)}")
    q = [i for i in T if M[i]["set"] == "cases"]; good = {}
    for i in q: g, bad = K[M[i]["id"]]; good[i] = all(has(T[i], x) for x in g) and not has(T[i], bad)
    for v in dict.fromkeys(M[i]["voice"] for i in q): w = [good[i] for i in q if M[i]["voice"] == v]; r["key_"+v] = f"{sum(w)}/{len(w)}"
    print("  meaning kept:", sum(good.values()), "/", len(good), {k[4:]: v for k, v in r.items() if k.startswith("key_")})
    for i in q:
        if not good[i] and M[i]["voice"] in ("shubham", "dua"): print(f"    LOST {M[i]['id']:9} {M[i]['voice']:7} {M[i]['text']}  →  {T[i].strip()}")
    x = sorted(L[i] for i in L if M[i]["set"] in ("cases", "turns", "real")); r["latency_p50"], r["latency_p95"] = round(st.median(x), 2), round(x[int(.95*(len(x)-1))], 2)
    print("  after speech ends:", r["latency_p50"], "s median,", r["latency_p95"], "s p95", "(final turn event, over the internet)" if C else "(plain Python runtime on this GPU, 12 turns; a serving runtime will differ)")
    if C: r["cut_in_pause"] = f"{sum(C.values())}/{len(C)}"; print("  replied during an 800 ms hesitation:", r["cut_in_pause"])
    r["meaning"] = f"{sum(good.values())}/{len(good)}"; out[n] = r; json.dump(T, open(f"{O}/text_{n}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
json.dump(out, open(f"{O}/scores.json", "w"), indent=1)
