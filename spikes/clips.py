"""One list of audio clips, so every speech-to-text model hears exactly the same thing. Writes out/clips/*.wav (16 kHz mono) + manifest.
 real     20 real people saying one support line          bench / noisy   the same 30 real Hinglish clips, clean and with noise
 cases    40 money / yes-no / opposite-meaning lines      turns           60 labelled turns (feeds the LLM test)
 pause    10 lines with a hesitation stretched to 800 ms  agent           our agent's own lines (checks the voices)
Synthetic: AssemblyAI TTS, 2 voices; cases also in the open voices for the first 18 lines, so no vendor is only tested on its own voice."""
import os, io, glob, json, random, sys, numpy as np, soundfile as sf, librosa, pyarrow.parquet as pq
sys.dont_write_bytecode = True
from common import ECOM, AGENT
H = os.path.dirname(os.path.abspath(__file__)); O = f"{H}/out/clips"; os.makedirs(O, exist_ok=True); M = []
def load(x):
    a, sr = sf.read(x, dtype="float32"); a = a.mean(1) if a.ndim > 1 else a
    return librosa.resample(a, orig_sr=sr, target_sr=16000) if sr != 16000 else a
def add(set_, id_, voice, a, text, **k):
    a = librosa.effects.trim(a, top_db=40)[0] if set_ != "noisy" else a; f = f"{O}/{len(M):03}.wav"
    sf.write(f, a, 16000); M.append(dict(n=len(M), set=set_, id=id_, voice=voice, file=f, sec=round(len(a)/16000, 2), text=text, **k)); return a
for f in sorted(glob.glob(f"{H}/data/ecom/*.wav")): add("real", os.path.basename(f)[:40], "person", load(f), ECOM)
G = f"{H}/data/golden/data/golden/v1/splits/hinglish_"; A, B = pq.read_table(G+"clean.parquet"), pq.read_table(G+"noisy.parquet"); C = A.column_names
tc = next(c for c in ("text", "transcript", "sentence", "transcription") if c in C); ac = next(c for c in ("audio", "bytes", "flac") if c in C); k = 0
for i in random.Random(7).sample(range(len(A)), 200):
    ra, rb = A.slice(i, 1).to_pylist()[0], B.slice(i, 1).to_pylist()[0]; get = lambda r: load(io.BytesIO(r[ac]["bytes"] if isinstance(r[ac], dict) else r[ac])); a = get(ra)
    if 1.5 < len(a)/16000 < 10 and ra[tc] == rb[tc]: add("bench", str(i), "person", a, ra[tc]); add("noisy", str(i), "person", get(rb), rb[tc]); k += 1
    if k == 30: break
for r in json.load(open(f"{H}/out/tts/aai/index.json", encoding="utf-8")):
    if "error" in r: continue
    a = load(r["file"]); s = {"cust": "cases", "turn": "turns", "pause": "pause", "ready": "agent"}[r["kind"]]
    if s != "pause": add(s, r["id"], r["voice"], a, r["text"]); continue
    a = librosa.effects.trim(a, top_db=40)[0]; iv = librosa.effects.split(a, top_db=32, frame_length=1024, hop_length=160)
    gaps = [(iv[j+1][0]-iv[j][1], iv[j][1], iv[j+1][0]) for j in range(len(iv)-1) if iv[j][1] > 4000]
    if not gaps or max(gaps)[0] < 1600: print("no usable pause:", r["id"], r["voice"]); continue
    g, x, y = max(gaps); q = (x+y)//2; a = np.concatenate([a[:q], np.zeros(max(0, 12800-g), np.float32), a[q:]]); d = len(a); x0 = x
    add("pause", r["id"], r["voice"], a, r["text"], pause_start=round(x0/16000, 2), pause_end=round((x0+max(g, 12800))/16000, 2))
for e in ("kokoro", "tiny"):
    R = {i: b for i, _, b in AGENT}
    for r in json.load(open(f"{H}/out/tts/{e}/index.json", encoding="utf-8")):
        if r["kind"] == "cust": add("cases", r["id"], e, load(r["file"]), r["text"])
        elif r["kind"] == "ready": add("agent", r["id"], e, load(r["file"]), R[r["id"]])
json.dump(M, open(f"{O}/manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter((m["set"], m["voice"]) for m in M), round(sum(m["sec"] for m in M)/60, 1), "min")
