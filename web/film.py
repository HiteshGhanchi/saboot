"""Films a real call on the running server, for the demo video.

A computer voice plays the customer into the page's microphone. Everything else is the real thing: the page, listening, the model,
the decision and the voice. Nothing is cut or sped up here. Needs Chrome, and the server running with voice on.

SABOOT_AT=127.0.0.1:8000 python web/film.py call|console OUT_FOLDER
web/tell.py turns the scenes into the video."""
import asyncio, base64, contextlib, io, json, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
import soundfile as sf, websockets
sys.path[:0] = [".", "evals", "web"]; sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from live_call import voice

URL, PORT = os.environ.get("SABOOT_AT", "127.0.0.1:8000"), int(os.environ.get("FILM_PORT", 9333))
CHROME = os.environ.get("CHROME", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
LINES = ["हेलो, मेरा केटल टूटा हुआ आया है।", "PHOTO", "मुझे पैसे वापस चाहिए।", "हाँ, भेज दो।", "कल तक आ जाएगा ना?", "मुझे किसी इंसान से बात करनी है।"]

# The page's microphone becomes a line we can play clips into, and every sound the page plays is noted with its time.
HOOK = """(()=>{const log=window.__sounds=[];let mc,md;
const b64=b=>{const u=new Uint8Array(b);let s="";for(let i=0;i<u.length;i+=8192)s+=String.fromCharCode(...u.subarray(i,i+8192));return btoa(s)};
navigator.mediaDevices.getUserMedia=async()=>{mc=new AudioContext({sampleRate:16000});await mc.resume();md=mc.createMediaStreamDestination();
 const n=mc.createBuffer(1,32000,16000),d=n.getChannelData(0);for(let i=0;i<32000;i++)d[i]=(Math.random()-.5)*.001;const s=mc.createBufferSource();s.buffer=n;s.loop=true;s.connect(md);s.start();return md.stream};
window.__say=async a=>{const b=await mc.decodeAudioData(Uint8Array.from(atob(a),c=>c.charCodeAt(0)).buffer),s=mc.createBufferSource();s.buffer=b;s.connect(md);s.mic=1;s.start();return b.duration};
const st=AudioBufferSourceNode.prototype.start,sp=AudioBufferSourceNode.prototype.stop;
AudioBufferSourceNode.prototype.start=function(...a){if(!this.loop){this.note={at:Date.now()/1000,who:this.mic?"customer":"saboot",rate:this.buffer.sampleRate,pcm:b64(this.buffer.getChannelData(0).slice().buffer)};log.push(this.note)}return st.apply(this,a)};
AudioBufferSourceNode.prototype.stop=function(...a){if(this.note)this.note.cut=Date.now()/1000;return sp.apply(this,a)}})()"""


class Page:
    """Drives Chrome and keeps every picture it draws."""
    def __init__(self, ws, out): self.ws, self.out, self.n, self.wait, self.shots, self.errors = ws, out, 0, {}, [], []

    async def read(self):
        async for raw in self.ws:
            m = json.loads(raw)
            if "id" in m: self.wait.pop(m["id"]).set_result(m)
            elif m["method"] == "Page.screencastFrame":
                p = m["params"]; name = f"{len(self.shots):05d}.jpg"; (self.out / name).write_bytes(base64.b64decode(p["data"]))
                self.shots.append((p["metadata"]["timestamp"], name)); asyncio.ensure_future(self.do("Page.screencastFrameAck", sessionId=p["sessionId"]))
            elif m["method"] == "Runtime.exceptionThrown": self.errors.append(m["params"]["exceptionDetails"]["text"])

    async def do(self, method, **params):
        self.n += 1; f = self.wait[self.n] = asyncio.get_event_loop().create_future()
        await self.ws.send(json.dumps(dict(id=self.n, method=method, params=params))); m = await f
        if "error" in m: raise RuntimeError(f"{method}: {m['error']}")
        return m["result"]

    async def js(self, code):
        r = await self.do("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True, userGesture=True)
        if "exceptionDetails" in r: raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", code))
        return r["result"].get("value")

    async def until(self, code, limit=30):
        end = time.time() + limit
        while not await self.js(code):
            if time.time() > end: raise TimeoutError(code)
            await asyncio.sleep(.1)

    async def film(self): await self.do("Page.startScreencast", format="jpeg", quality=92, maxWidth=2400, maxHeight=1350)

    async def glide(self, to, seconds, box="document.scrollingElement"):
        """Scrolls smoothly, the way a hand would."""
        await self.js(f"new Promise(r=>{{const b={box},a=b.scrollTop,t0=performance.now(),f=t=>{{const x=Math.min(1,(t-t0)/{seconds * 1000});b.scrollTop=a+({to}-a)*(x*x*(3-2*x));x<1?requestAnimationFrame(f):r()}};requestAnimationFrame(f)}})")


@contextlib.asynccontextmanager
async def chrome(out, port, w, h):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        app = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={home}", "--no-first-run", "--mute-audio", "--autoplay-policy=no-user-gesture-required", f"--window-size={w},{h}", "--hide-scrollbars", "about:blank"], stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try: tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2)); break
                except OSError: await asyncio.sleep(.2)
            async with websockets.connect(next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"], max_size=None) as ws:
                p = Page(ws, out); reader = asyncio.create_task(p.read())
                for d in ("Page", "Runtime"): await p.do(d + ".enable")
                await p.do("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
                yield p; reader.cancel()
        finally: app.terminate(); app.wait(10)


async def shoot(scene, out, lines=LINES):
    out.mkdir(parents=True, exist_ok=True); marks = []; mark = lambda what: (marks.append((time.time(), what)), print(f"{time.time() - marks[0][0]:6.1f}  {what}", flush=True))
    clips = {t: base64.b64encode(wav(t)).decode() for t in lines if t != "PHOTO"} if scene == "call" else {}
    async with chrome(out, PORT, 2400, 1350) as p:  # the page at 1600 by 900, drawn 1.5 times larger so the video can move in close
        await p.do("Page.addScriptToEvaluateOnNewDocument", source=HOOK + ";addEventListener('DOMContentLoaded',()=>document.documentElement.style.zoom=1.5)")
        go = lambda path: p.do("Page.navigate", url=f"http://{URL}{path}")
        case, sounds = None, []
        if scene == "call":
            await go("/shop"); await p.until("document.querySelectorAll('#orders button').length>0"); await p.film(); mark("shop"); await asyncio.sleep(1)
            await p.js("[...document.querySelectorAll('#orders button')].find(b=>b.textContent.includes('SB-10482')).click()"); await asyncio.sleep(.7)
            await p.js("$('call').click()"); mark("call")
            quiet = "document.querySelectorAll('.a').length>%d&&!now&&!queue.length&&gone==0&&$('state').textContent=='Listening'"
            await p.until(quiet % 0)
            for t in lines:
                await asyncio.sleep(.4); said = await p.js("document.querySelectorAll('.a').length"); mark(t)
                if t == "PHOTO": await p.js("$('sample').click()")
                else: await asyncio.sleep(await p.js(f"__say('{clips[t]}')"))
                await p.until(quiet % said, 40)
                mark("  -> " + " | ".join(await p.js(f"[...document.querySelectorAll('.a')].slice({said}).map(e=>e.firstChild.textContent)")))
                print("       ", (await p.js("$('behind').textContent")).replace("\n", " · ")[:400], flush=True)
            await asyncio.sleep(1.5); case = await p.js("cs.case_id"); sounds = await p.js("window.__sounds")
        if scene == "console":
            await go("/console"); await p.until("document.querySelectorAll('#list button').length>0"); await p.js("document.querySelector('#list button').click()"); await asyncio.sleep(1)
            await p.film(); mark("console"); await asyncio.sleep(6); await p.glide("700", 3); await asyncio.sleep(4)
        mark("end"); await p.do("Page.stopScreencast")
        (out / "take.json").write_text(json.dumps(dict(case=case, marks=marks, shots=p.shots, sounds=sounds, errors=p.errors), ensure_ascii=False), encoding="utf-8")
        print(len(p.shots), "pictures,", len(sounds), "sounds, errors:", p.errors, flush=True)


def wav(text):
    b = io.BytesIO(); import numpy as np; sf.write(b, np.frombuffer(voice(text), "<i2"), 16000, format="WAV"); return b.getvalue()


if __name__ == "__main__": asyncio.run(shoot(sys.argv[1], Path(sys.argv[2])))
