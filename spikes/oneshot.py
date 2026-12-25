"""Deepgram's one-shot service as the second listener: same 180 replies, same rule (it must also say yes)."""
import json, sys, time, httpx, statistics as st
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "."); sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from saboot.agent.mind import secret
from saboot.core import hearing as h
R = None
src = open("spikes/confirm_say.py", encoding="utf-8").read(); ns = {}; exec(src[src.index("R = ["):src.index("if __name__")], ns); R = ns["R"]
H = httpx.Client(timeout=15, headers={"Authorization": f"Token {secret('DEEPGRAM_API_KEY')}", "Content-Type": "audio/wav"})
def go(j):
    t, m, lang = j; s = time.perf_counter(); r = H.post(f"https://api.deepgram.com/v1/listen?model=nova-3&language={lang}", content=open(m["file"], "rb").read()); r.raise_for_status()
    return r.json()["results"]["channels"][0]["alternatives"][0]["transcript"], round((time.perf_counter()-s)*1000)
C = [(t, m) for t in ("clips_confirm", "clips_fresh") for m in json.load(open(f"spikes/out/{t}.json", encoding="utf-8"))]
maya = {t: json.load(open(f"spikes/out/text_maya-fast_{t}.json", encoding="utf-8")) for t in ("clips_confirm", "clips_fresh")}
for lang in ("multi", "hi"):
    with ThreadPoolExecutor(4) as e: X = list(e.map(go, [(t, m, lang) for t, m in C]))
    x = sorted(ms for _, ms in X); wrong = []; ok = n = alone = 0
    for (t, m), (d, _) in zip(C, X):
        want = R[int(m["id"])][1]; a = h.tidy(maya[t][str(m["n"])]); v = h.reply(a, 55)[0]; n += want == "yes"
        alone += h.reply(d, 55)[0] == "yes" != want
        if v == "yes" and h.one_word(a) and h.reply(d, 55)[0] != "yes": v = "unclear"
        ok += v == want == "yes"
        if v == "yes" != want: wrong.append((m["text"], a, d))
    print(f"nova-3 {lang}: with Maya wrong yes {len(wrong)} {wrong} | clear yes {ok}/{n} | alone wrong yes {alone} | median {st.median(x):.0f} ms, p95 {x[int(.95*len(x))]} ms")
