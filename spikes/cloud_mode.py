"""Listening for servers without a graphics card: Deepgram one-shot on the same clips. Writes out/asr_nova3-hi.json for score.py."""
import json, sys, time, httpx
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "."); sys.dont_write_bytecode = True
from saboot.agent.mind_keys import secret
H = httpx.Client(timeout=20, headers={"Authorization": f"Token {secret('DEEPGRAM_API_KEY')}", "Content-Type": "audio/wav"})
M = [m for m in json.load(open("spikes/out/clips/manifest.json", encoding="utf-8")) if m["set"] in ("cases", "real", "bench", "noisy", "turns")]
def go(m):
    s = time.perf_counter(); r = H.post("https://api.deepgram.com/v1/listen?model=nova-3&language=hi", content=open(m["file"], "rb").read()); r.raise_for_status()
    return dict(n=m["n"], hyp=r.json()["results"]["channels"][0]["alternatives"][0]["transcript"], ms=(time.perf_counter() - s) * 1000)
with ThreadPoolExecutor(5) as e: json.dump(list(e.map(go, M)), open("spikes/out/asr_nova3-hi.json", "w", encoding="utf-8"), ensure_ascii=False)
