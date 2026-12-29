"""Real spoken calls against the running server: a computer voice plays the customer, sent in real time like a microphone.

python evals/live_call.py [kettle|tracking|cancel ...]     needs the server running with voice on, here or at SABOOT_AT"""
import asyncio, hashlib, io, json, os, sys
from pathlib import Path
import httpx, numpy as np, soundfile as sf, websockets
sys.path.insert(0, "."); sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from saboot.agent.mind_keys import secret
from saboot.sim.seed import owner

CALLS = {"otp": ("SB-10482", ["मेरा ओटीपी चार आठ दो नौ एक तीन है।"]),
    
    "kettle": ("SB-10482", ["हेलो, मेरा केटल टूटा हुआ आया है।", "PHOTO", "मुझे पैसे वापस चाहिए।", "हाँ, भेज दो।", "कल तक आ जाएगा ना?"]),
    "tracking": ("SB-10477", ["मेरा बैग अभी तक नहीं आया, कहाँ है?"]),
    "late": ("SB-10470", ["ये जींस मुझे पसंद नहीं आई, वापस करनी है।"]),
    "intime": ("SB-10479", ["मेरे जूते टाइट हैं, वापस करने हैं।", "हाँ, कर दो।"]),
    "fixed": ("SB-10483", ["मेरा एयर फ्रायर चालू नहीं हो रहा।", "नहीं, अब भी नहीं चला।", "हाँ, अब चल गया।"]),
    "repair": ("SB-10398", ["मेरा वाईफ़ाई बार बार कट रहा है।", "ये कर लिया, कुछ नहीं हुआ।", "अब भी वही हाल है।", "हाँ, कर दो।"]),
    "cancel": ("SB-10490", ["मुझे यह ऑर्डर कैंसल करना है।", "हाँ।"]),
}
URL, CLIPS = os.environ.get("SABOOT_AT", "http://127.0.0.1:8000").rstrip("/"), Path("data/clips")  # SABOOT_AT can be the live link
H = httpx.Client(timeout=30)


def voice(text):
    """Customer lines come from a different company's voice than the agent's."""
    f = CLIPS / (hashlib.sha1(text.encode()).hexdigest()[:12] + ".wav")
    if not f.exists():
        r = H.post("https://tts.us.assemblyai.com/v1/speech", json=dict(text=text, voice_id="aai-dua", language="hindi", container="wav", sample_rate=16000, stream=False), headers={"Authorization": secret("ASSEMBLYAI_API_KEY")})
        r.raise_for_status(); CLIPS.mkdir(parents=True, exist_ok=True); f.write_bytes(r.content)
    x, sr = sf.read(io.BytesIO(f.read_bytes()), dtype="int16"); assert sr == 16000, sr
    loud = np.flatnonzero(np.abs(x.astype(int)) > 300); return x[max(0, loud[0] - 800):loud[-1] + 800].tobytes()


async def call(name):
    order, lines = CALLS[name]
    clips = {t: await asyncio.to_thread(voice, t) for t in lines if t != "PHOTO"}
    H.post(f"{URL}/api/signin", json={"customer": owner(order)}); c = H.post(f"{URL}/api/calls", json={"order_id": order}).json()
    rng = np.random.default_rng(1); waits = []; mic = asyncio.Queue(); stop = False; log = []
    async with websockets.connect(f"{URL.replace('http', 'ws', 1)}/ws/{c['case_id']}?token={c['token']}", max_size=None, additional_headers={"Cookie": "; ".join(f"{k}={v}" for k, v in H.cookies.items())}) as ws:
        async def microphone():
            q = b""
            while not stop:
                if not q and not mic.empty(): q = mic.get_nowait()
                f, q = q[:1024], q[1024:]
                f = f.ljust(1024, b"\0"); x = np.frombuffer(f, "<i2").astype(int) + rng.integers(-30, 30, 512)
                await ws.send(np.clip(x, -32768, 32767).astype("<i2").tobytes()); await asyncio.sleep(.032)
                if not q and mic.empty(): idle.set()
        idle = asyncio.Event(); task = asyncio.create_task(microphone()); loop = asyncio.get_event_loop()
        async def answer(t0=None):
            first = None
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), 25))
                if m["type"] == "heard": log.append(f"  heard: {m['text']}")
                if m["type"] == "behind": log.append(f"  {m['model']} by {m['heard_by']}, second={m['second']}, {m['ms']}")
                if m["type"] == "say":
                    if first is None and t0: first = loop.time() - t0; waits.append(first)
                    log.append(f"  Saboot: {m['text']}" + ("" if m["audio"] else "  [no sound]")); await ws.send(json.dumps({"type": "played", "id": m["id"]}))
                    if m["last"]: return
        await answer()
        for t in lines:
            if t == "PHOTO":
                log.append("[photo]"); await asyncio.to_thread(lambda: H.post(f"{URL}/api/cases/{c['case_id']}/photo?sample=ok", headers={"X-Case-Token": c["token"]})); await answer(); continue
            log.append("Customer: " + t); idle.clear(); mic.put_nowait(clips[t]); await asyncio.sleep(.05); idle.clear(); await idle.wait()
            try: await answer(loop.time())
            except asyncio.TimeoutError: log.append("  NO ANSWER"); break
        stop = True; await task
    r = H.get(f"{URL}/api/cases/{c['case_id']}", headers={"X-Case-Token": c["token"]}).json()
    print(f"\n=== {name}: {r['stage']}, {r['action'] and (r['action']['kind'], r['action']['amount'], r['action']['state'])}, first sound after speech: {[round(w, 2) for w in waits]} s"); print("\n".join(log), flush=True)


async def main():
    for _ in range(60):
        s = H.get(f"{URL}/api/status").json()
        if s["voice"]: break
        await asyncio.sleep(1)
    print(s)
    for n in sys.argv[1:] or CALLS: await call(n)
if __name__ == "__main__": asyncio.run(main())
