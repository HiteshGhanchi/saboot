"""usage: python cloud.py deepgram|assemblyai [sessions]    Streams every clip in real time, the way a phone call would.
Clips are laid on timelines (2.2 s of silence after each) and sent as 80 ms chunks. Raw server messages with arrival times go to out/cloud_<svc>.json."""
import os, json, sys, asyncio, time, random, numpy as np, soundfile as sf, websockets
from urllib.parse import urlencode
svc = sys.argv[1]; K = int(sys.argv[2]) if len(sys.argv) > 2 else 5; H = os.path.dirname(os.path.abspath(__file__)); GAP, CH = 2.2, 1280; TAG = os.environ.get("CLIPS", "")   # CLIPS=clips_confirm uses that list
M = json.load(open(f"{H}/out/{TAG or 'clips/manifest'}.json", encoding="utf-8")); random.Random(3).shuffle(M)
if "--quick" in sys.argv: M = M[:4]; K = 1
if svc == "deepgram":
    URL = "wss://api.deepgram.com/v2/listen?" + urlencode([("model", "flux-general-multi-v1.5"), ("encoding", "linear16"), ("sample_rate", 16000), ("language_hint", "hi")] + ([] if os.environ.get("HI") else [("language_hint", "en")]))
    HD, BYE = {"Authorization": "Token " + os.environ["DEEPGRAM_API_KEY"]}, {"type": "CloseStream"}
else:
    URL = "wss://streaming.assemblyai.com/v3/ws?" + urlencode(dict(speech_model="assemblyai-stt-3-7-realtime-agent", sample_rate=16000, **({"language_codes": '["hi"]'} if os.environ.get("HI") else {})))  # their docs: leave language unset for mixed-language speech
    HD, BYE = {"Authorization": os.environ["ASSEMBLYAI_API_KEY"]}, {"type": "Terminate"}
async def session(clips, no):
    parts, plan, pos = [np.zeros(8000, np.float32)], [], .5
    for m in clips:
        a, _ = sf.read(m["file"], dtype="float32"); plan.append(dict(n=m["n"], start=round(pos, 3), end=round(pos+len(a)/16000, 3))); parts += [a, np.zeros(int(GAP*16000), np.float32)]; pos += len(a)/16000 + GAP
    pcm = (np.clip(np.concatenate(parts), -1, 1)*32767).astype("<i2"); msgs = []; late = 0
    if svc == "assemblyai": await asyncio.sleep(62*(no//5))      # free accounts may open 5 sessions a minute
    try:
        async with websockets.connect(URL, additional_headers=HD, max_size=None, open_timeout=20) as ws:
            t0 = time.perf_counter()
            async def rx():
                try:
                    async for x in ws:
                        if isinstance(x, str): msgs.append([round(time.perf_counter()-t0, 3), json.loads(x)])
                except websockets.ConnectionClosed as e: msgs.append([round(time.perf_counter()-t0, 3), {"type": "closed", "why": str(e)}])
            R = asyncio.create_task(rx())
            for i in range(0, len(pcm), CH):
                d = t0 + (i+CH)/16000 - time.perf_counter()          # a chunk can only be sent once it has been "spoken"
                if d > 0: await asyncio.sleep(d)
                else: late = max(late, -d)
                await ws.send(pcm[i:i+CH].tobytes())
            await ws.send(json.dumps(BYE))
            try: await asyncio.wait_for(R, 8)
            except asyncio.TimeoutError: pass
    except Exception as e: msgs.append([-1, {"type": "failed", "why": f"{type(e).__name__}: {str(e)[:200]}"}])
    return dict(no=no, plan=plan, msgs=msgs, late=round(late, 3))
async def main():
    lanes = [[] for _ in range(K)]
    for m in sorted(M, key=lambda m: -m["sec"]): min(lanes, key=lambda l: sum(x["sec"]+GAP for x in l)).append(m)
    for l in lanes: random.Random(5).shuffle(l)
    print(svc, len(M), "clips,", K, "streams of about", round(sum(x["sec"]+GAP for x in lanes[0])), "s", flush=True)
    S = await asyncio.gather(*[session(l, i) for i, l in enumerate(lanes)])
    json.dump(S, open(f"{H}/out/cloud_{svc}{'_'+TAG if TAG else ''}{'_quick' if '--quick' in sys.argv else ''}.json", "w", encoding="utf-8"), ensure_ascii=False)
    for s in S: print(s["no"], len(s["msgs"]), "messages, sender lag max", s["late"], "s", [m for t, m in s["msgs"] if m.get("type") in ("failed", "closed", "Error")][:2])
asyncio.run(main())
