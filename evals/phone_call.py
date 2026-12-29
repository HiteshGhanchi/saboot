"""Phone calls against the running server, without a phone company: this script plays the company and the caller.
Sound goes both ways at 8 kHz in real time, and a mark comes back only when the line would have finished playing.

SABOOT_PHONE_KEY=<16+ characters> python -m saboot, then with the same key: python evals/phone_call.py [exotel|twilio|asterisk] [refund|pickup|bag]"""
import asyncio, base64, json, os, struct, sys, time
import numpy as np, websockets
sys.path[:0] = [".", "evals"]
from live_call import H, URL, voice
from saboot.api.app import phone

from_ulaw, to_ulaw = phone.from_ulaw, phone.to_ulaw

CALLS = {
    "refund": ["हेलो, मेरा केटल टूटा हुआ आया है।", "PHOTO", "मुझे पैसे वापस चाहिए।", "हाँ, भेज दो।"],
    "pickup": ["हेलो, मेरा केटल टूटा हुआ आया है।", "मेरे पास फ़ोटो नहीं है।", "KEY 1", "KEY 1"],
    "bag": ["मेरा बैग अभी तक नहीं आया, कहाँ है?"],
}


class Company:
    def __init__(self, twilio): self.tw, self.sid = twilio, {"streamSid" if twilio else "stream_sid": "S1"}
    async def dial(self):
        self.ws = await websockets.connect(f"ws://{URL}/phone/{os.environ['SABOOT_PHONE_KEY']}", max_size=None)
        await self.put(event="connected"); await self.put(event="start", start={"from": "+910000000101", "media_format": {"sample_rate": "8000"}})
    async def put(self, **m): await self.ws.send(json.dumps(m | self.sid))
    async def sound(self, pcm): await self.put(event="media", media=dict(payload=base64.b64encode(to_ulaw(pcm) if self.tw else pcm).decode()))
    async def key(self, d): await self.put(event="dtmf", dtmf=dict(digit=d))
    async def mark(self, name): await self.put(event="mark", mark=dict(name=name))
    async def get(self):
        m = json.loads(await self.ws.recv()); b = base64.b64decode(m.get("media", {}).get("payload", ""))
        return m["event"], from_ulaw(b) if self.tw else b, m.get("mark", {}).get("name")
    async def bye(self): await self.ws.close()


class Asterisk:
    async def dial(self): self.r, self.w = await asyncio.open_connection("127.0.0.1", int(os.environ["SABOOT_EXCHANGE"])); await self.put(1, bytes(16))
    async def put(self, kind, b): self.w.write(struct.pack(">BH", kind, len(b)) + b); await self.w.drain()
    async def sound(self, pcm): await self.put(0x10, pcm)
    async def key(self, d): await self.put(3, d.encode())
    async def get(self): k, n = struct.unpack(">BH", await self.r.readexactly(3)); return ("media" if k == 0x10 else "end"), await self.r.readexactly(n), None
    async def bye(self): await self.put(0, b""); self.w.close()


def half(pcm):
    x = np.frombuffer(pcm, "<i2").astype(float); f = np.fft.rfft(x); n = len(x) // 2
    return np.clip(np.fft.irfft(f[:n // 2 + 1], n) / 2, -32768, 32767).astype("<i2").tobytes()


async def call(line, name):
    steps = CALLS[name]; clips = {t: half(await asyncio.to_thread(voice, t)) for t in steps if t != "PHOTO" and t[:3] != "KEY"}
    await line.dial(); mic, ends, got = b"", 0., asyncio.Event(); rng = np.random.default_rng(1); waits = []; over = False; first = None; t0 = 0

    async def microphone():
        nonlocal mic
        due = time.monotonic()
        while not over:
            f, mic = mic[:320].ljust(320, b"\0"), mic[320:]
            await line.sound(np.clip(np.frombuffer(f, "<i2").astype(int) + rng.integers(-30, 30, 160), -32768, 32767).astype("<i2").tobytes())
            due += .02; await asyncio.sleep(max(0, due - time.monotonic()))

    async def ear():
        nonlocal ends, first
        while True:
            kind, pcm, mark = await line.get(); now = time.monotonic()
            if kind == "media": ends = max(ends, now) + len(pcm) / 16000; first = first or now; got.set()
            elif kind == "clear": ends = now
            elif kind == "mark": asyncio.get_running_loop().call_later(max(0, ends - now), lambda m=mark: asyncio.ensure_future(line.mark(m)))
            else: return

    async def answered():
        """The reply has started, and then nothing more has come for a second after its end."""
        await asyncio.wait_for(got.wait(), 30)
        while time.monotonic() < ends + 1.2: await asyncio.sleep(.05)
    jobs = [asyncio.create_task(microphone()), asyncio.create_task(ear())]
    try:
        await answered()
        for t in steps:
            got.clear(); first = None
            if t == "PHOTO":
                H.post(f"http://{URL}/api/signin", json=dict(customer="C-101")); c = next(x for x in H.get(f"http://{URL}/api/orders").json()["orders"] if x["on_phone"]); s = H.post(f"http://{URL}/api/calls", json=dict(order_id=c["id"])).json()
                H.post(f"http://{URL}/api/cases/{s['case_id']}/photo?sample=ok", headers={"X-Case-Token": s["token"]}); t0 = 0
            elif t[:3] == "KEY": await line.key(t[4:]); t0 = 0
            else: mic = clips[t]; t0 = time.monotonic() + len(mic) / 16000
            await answered()
            if t0: waits.append(round(first - t0, 2))
    finally:
        over = True; await jobs[0]
    x = H.get(f"http://{URL}/api/console").json()["cases"][0]; d = H.get(f"http://{URL}/api/console/{x['id']}").json(); await line.bye(); jobs[1].cancel()
    a = d["action"]
    print(f"\n=== {name}: {d['case']['stage']}, {a and (a['kind'], a['state'])}, first sound after speech: {waits} s")
    for t in d["turns"]: print("  heard:", t["text"], t["ms"])
    for u in d["said"]: print("  Saboot:" if u["heard"] else "  Saboot (not heard to the end):", u["show"], flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]; kind = a[0] if a else "exotel"
    for n in a[1:] or CALLS:
        H.post(f"http://{URL}/api/demo", json=dict(do="reset")); asyncio.run(call(Asterisk() if kind == "asterisk" else Company(kind == "twilio"), n))
