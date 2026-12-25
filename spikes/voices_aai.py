"""Speak every case with AssemblyAI TTS. Key from ASSEMBLYAI_API_KEY (never printed). Clips: out/tts/aai/."""
import os, json, time, urllib.request, urllib.error, io, sys, numpy as np, soundfile as sf
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode = True
from cases import ALL, PAUSE
from common import AGENT
from llm_cases import TURNS
H = os.path.dirname(os.path.abspath(__file__)); out = f"{H}/out/tts/aai"; os.makedirs(out, exist_ok=True)
V = {"shubham": "aai-shubham", "dua": "aai-dua"}
J = [("cust", i, t, v) for i, t, *_ in ALL for v in V] + [("pause", i, t.replace("| ", ""), v) for i, t in PAUSE for v in V] \
  + [("turn", str(k), t, ("shubham", "dua")[k % 2]) for k, t in enumerate(TURNS)] + [("ready", i, b, "dua") for i, _, b in AGENT]
def go(j):
    kind, i, text, v = j; f = f"{out}/{kind}_{i}_{v}.wav"
    if os.path.exists(f): return dict(kind=kind, id=i, voice=v, text=text, file=f)
    body = json.dumps(dict(text=text, voice_id=V[v], language="hindi", container="wav", sample_rate=24000, stream=False)).encode()
    for a in range(6):
        try:
            t = time.perf_counter()
            r = urllib.request.urlopen(urllib.request.Request("https://tts.us.assemblyai.com/v1/speech", body, {"Authorization": os.environ["ASSEMBLYAI_API_KEY"], "Content-Type": "application/json"}), timeout=40)
            b = r.read(); dt = time.perf_counter() - t; x, sr = sf.read(io.BytesIO(b)); sf.write(f, x, sr)
            return dict(kind=kind, id=i, voice=v, text=text, file=f, ms=round(dt*1000), audio_s=round(len(x)/sr, 2), chars=int(r.headers.get("x-tts-billed-characters") or 0))
        except urllib.error.HTTPError as e:
            err = f"{e.code} {e.read()[:160].decode(errors='replace')}"
            if e.code == 429: time.sleep(4*(a+1)); continue
            break
        except Exception as e: err = str(e)[:120]; time.sleep(1)
    return dict(kind=kind, id=i, voice=v, text=text, error=err)
n = int(sys.argv[1]) if len(sys.argv) > 1 else len(J); t0 = time.perf_counter()
with ThreadPoolExecutor(4) as e: R = list(e.map(go, J[:n]))
if n == len(J): json.dump(R, open(f"{out}/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
g = [r for r in R if "ms" in r]; bad = [r for r in R if "error" in r]
print(f"{len(R)} clips, {len(bad)} failed, {sum(r['chars'] for r in g)} characters billed, {time.perf_counter()-t0:.0f}s", bad[:2])
if g: print("full clip: median", sorted(r["ms"] for r in g)[len(g)//2], "ms for", sorted(r["audio_s"] for r in g)[len(g)//2], "s of audio")
