"""How should a one-word reply be treated? Compares policies on the 180 spoken replies (30 phrases, 6 voices)."""
import json, re, sys
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from confirm import reply
from confirm_say import R
from rules import words
def tidy(t): return re.sub(r"\s+l\s*$", "", t)       # Maya writes the Hindi full stop as a lone "l"
S = {}
for tag, aai in (("clips_confirm", "clips_confirm"), ("clips_fresh", "clips_fresh_hi")):
    X = {"deepgram": f"text_deepgram_{tag}", "assemblyai": f"text_assemblyai_{aai}", "maya": f"text_maya-fast_{tag}"}
    X = {k: json.load(open(f"out/{f}.json", encoding="utf-8")) for k, f in X.items()}
    for m in json.load(open(f"out/{tag}.json", encoding="utf-8")): S[tag, m["n"]] = (int(m["id"]), m["voice"], {k: tidy(v[str(m["n"])]) for k, v in X.items()})
def lone(t): return len(set(words(t))) <= 1
def score(name, f):
    ok = no = wy = ny = nn = 0; bad = []
    for k, v, h in S.values():
        w = R[k][1]; g = f(h); ny += w == "yes"; nn += w == "no"; ok += g == w == "yes"; no += g == w == "no"
        if g == "yes" != w: wy += 1; bad.append((R[k][0], v, h))
    print(f"{name:58} WRONG YES {wy} | yes accepted {ok}/{ny} | no understood {no}/{nn}", *(f"\n      {b}" for b in bad))
V = lambda t: reply(t, 55)[0]
for s in ("deepgram", "assemblyai", "maya"): score(f"{s}: accept a lone word", lambda h: V(h[s]))
for s in ("deepgram", "assemblyai", "maya"): score(f"{s}: a lone 'haan' always asks again", lambda h: "unclear" if V(h[s]) == "yes" and lone(h[s]) else V(h[s]))
def both(a, b):
    def f(h): x = V(h[a]); return "unclear" if x == "yes" and lone(h[a]) and V(h[b]) != "yes" else x
    return f
score("maya, lone 'haan' needs deepgram to agree", both("maya", "deepgram")); score("deepgram, lone 'haan' needs maya to agree", both("deepgram", "maya"))
