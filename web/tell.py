"""Turns the filmed call, the voices and web/stage.html into the demo video.

python web/tell.py slides FILM          photographs docs/slides, once for every press of the key
python web/tell.py plan FILM            works out the timing and mixes the sound
python web/tell.py draw FILM PART OF    photographs the stage, part PART of OF, so several can run at once
python web/tell.py join FILM OUT.mp4    needs `pip install av`
python web/tell.py sounds FILM web/sounds   the sounds of the calls, for the recorded calls on GitHub Pages; also needs av
python web/tell.py uncut FILM OUT.mp4   one call from start to end, nothing cut; also needs av
FILM holds the scenes from web/film.py and voice/ from web/voices.py. `slides` photographs the presentation for it first. There is no music."""
import asyncio, base64, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
sys.path[:0] = [".", "web", "evals"]; sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
FPS, RATE, ROOT = 25, 48000, Path(__file__).parents[1]


# ---------- sound ----------
def level(x, to=.1):
    loud = x[np.abs(x) > .012]; x = x * to / max(1e-4, np.sqrt(np.mean(loud ** 2))); return np.tanh(x * 1.1) / 1.1
def resample(x, rate): return np.interp(np.arange(int(len(x) * RATE / rate)) * rate / RATE, np.arange(len(x)), x).astype("f4")


# ---------- timing ----------
def presses():
    """The number of the first press of every slide."""
    from slides import SAY
    n, out = 0, {}
    for name, said in SAY.items(): out[name] = n; n += len(said)
    return out, n


async def slides(film):
    from film import chrome
    out = film / "slides"; out.mkdir(parents=True, exist_ok=True)
    async with chrome(out, 9349, 1920, 1080) as p:
        await p.do("Page.navigate", url=(ROOT / "docs/slides/index.html").as_uri()); await p.until("window.Deck"); await p.js("document.fonts.ready.then(()=>{document.head.append(Object.assign(document.createElement('style'),{textContent:'*{transition:none!important}#line{display:none}'}))})")
        for i in range(presses()[1]):
            await p.js(f"Deck.show({i},1);Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))"); r = await p.do("Page.captureScreenshot", format="png"); (out / f"{i:03d}.png").write_bytes(base64.b64decode(r["data"]))
        assert not p.errors, p.errors


def plan(film):
    import soundfile as sf
    from story import HEARD, LINES, tell
    first = presses()[0]
    wav = {}
    for n in LINES:
        x, rate = sf.read(film / f"voice/{n}.wav", dtype="float32"); x = resample(x, rate); loud = np.flatnonzero(np.abs(x) > .01); wav[n] = level(x[max(0, loud[0] - RATE // 20):loud[-1] + RATE // 8])
    long = {n: len(x) / RATE for n, x in wav.items()}; take, t0, heard = {}, {}, {}
    for f in ("kettle", "ask", "teach", "again", "exam"):
        take[f] = json.loads((film / f / "take.json").read_text(encoding="utf-8")); t0[f] = take[f]["marks"][0][0]
        heard[f] = [(s["at"] - t0[f], level(resample(np.frombuffer(base64.b64decode(s["pcm"]), "<f4"), s["rate"]), .105), s["who"]) for s in take[f]["sounds"]]
    mark = lambda f, what: next(t - t0[f] for t, w in take[f]["marks"] if w.startswith(what))
    m, caps, sound, scenes, cuts, cams, stills, tags = {}, [], [], [], [], [], [], []; now = .5

    def captions(text, start, seconds, who=None):
        """Each part of the English stays up for its share of the line."""
        parts = [p.strip() for p in text.split("|")]; size = sum(map(len, parts)); a = start
        for i, p in enumerate(parts):
            b = a + seconds * len(p) / size; caps.append(dict(a=a, b=b + (.15 if i == len(parts) - 1 else 0), text=p, **(dict(who=who) if who else {}))); a = b
    def say(n, gap=.3): nonlocal now; now += gap; m[n] = now; sound.append((now, wav[n])); captions(LINES[n], now, long[n]); now += long[n]
    def word(n, text): line = LINES[n].replace("|", ""); return m[n] + long[n] * line.index(text) / len(line)
    def scene(name): nonlocal now; now += .25 if scenes else 0; scenes and scenes[-1].__setitem__(2, now); scenes.append([name, now, 0])
    def slide(name, press, at=None): stills.append([now if at is None else at, f"slides/{first[name] + press:03d}.png"])
    def photo(file, at, *look): stills.append([at, file, *look])
    def show(f, source, speed=1., at=None): cuts.append([now if at is None else at, f, source, speed])
    def hold(): c = cuts[-1]; cuts.append([now, c[1], c[2] + (now - c[0]) * c[3], 0])
    def look(*to, at=0): cams.append([now + at, *to])
    def tag(text, seconds, at=None): a = now if at is None else at; tags.append([a, a + seconds, text])
    def hear(f, i, gap=.25, until=None):
        """One line of a call at its real speed. What was waiting time before it is left out."""
        nonlocal now; now += gap; a, x, who = heard[f][i]; full = len(x) / RATE; n = min(until or full, full); x = x[:int(n * RATE)].copy(); k = min(len(x), int(.08 * RATE)); x[-k:] *= np.linspace(1, 0, k)
        lead = min(gap, .25); cuts.append([now - lead, f, a - lead, 1]); sound.append((now, x)); captions(HEARD[f, i], now, n, "You" if who == "customer" else "Saboot"); m[f"{f}{i}"] = now; now += n
    def pause(f, i, after, need=.2):
        """Where the voice takes a breath, so a long line can end there."""
        x = heard[f][i][1]; e = np.array([np.sqrt(np.mean(x[j:j + 480] ** 2)) for j in range(0, len(x) - 480, 480)]) < .006; run = 0
        for j, quiet in enumerate(e):
            run = run + 1 if quiet and j * .01 >= after else 0
            if run * .01 >= need: return j * .01 - need / 2
        raise ValueError(f"no pause in {f} {i} after {after}")
    ns = dict(say=say, word=word, scene=scene, slide=slide, photo=photo, show=show, hold=hold, look=look, tag=tag, hear=hear, pause=pause, mark=mark, long=long, m=m, now=lambda: now)
    def wait(seconds): nonlocal now; now += seconds
    tell(wait=wait, **ns); scenes[-1][2] = now
    cuts.sort(key=lambda c: c[0]); cuts = [[a, cuts[i + 1][0] if i + 1 < len(cuts) else 1e9, *c] for i, (a, *c) in enumerate(cuts)]; cams.sort(); stills.sort(key=lambda s: s[0]); length = round(now * FPS) / FPS; voices = np.zeros(int(length * RATE))
    for a, x in sound: i = int(a * RATE); x = x[:len(voices) - i]; voices[i:i + len(x)] += x
    mix = np.tanh(voices * 1.5); mix *= .92 / np.abs(mix).max(); sf.write(film / "sound.wav", np.stack([mix, mix], 1).astype("f4"), RATE)
    folder = film.resolve().as_uri(); shots = {f: [[t - t0[f], f"{folder}/{f}/{x}"] for t, x in take[f]["shots"]] for f in take}
    for s in stills: s[1] = f"{folder}/{s[1]}" if s[1].startswith("slides/") else (ROOT / s[1]).as_uri()
    (film / "plan.json").write_text(json.dumps(dict(length=length, m=m, caps=caps, scenes=scenes, cuts=cuts, cam=cams, stills=stills, tags=tags, film=shots), ensure_ascii=False), encoding="utf-8")
    stamp = lambda t: f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{int(t % 60):02d},{int(t % 1 * 1000):03d}"
    (film / "captions.srt").write_text("\n".join(f"{i}\n{stamp(max(0, c['a']))} --> {stamp(c['b'])}\n{({'You': 'Customer'}.get(c['who'], c['who']) + ': ' if 'who' in c else '') + c['text']}\n" for i, c in enumerate(caps, 1)), encoding="utf-8")
    print(f"{int(length // 60)}:{length % 60:04.1f}", " ".join(f"{n}={a:.1f}" for n, a, _ in scenes)); assert 120 <= length < 180, "the guide asks for 2 to 3 minutes"


# ---------- picture ----------
async def draw(film, part, of, times=None):
    from film import chrome
    d = json.loads((film / "plan.json").read_text(encoding="utf-8")); n = round(d["length"] * FPS); out = film / ("look" if times else "frames"); out.mkdir(exist_ok=True)
    async with chrome(out, 9340 + part, 1920, 1080) as p:
        await p.do("Page.navigate", url=(ROOT / "web/stage.html").as_uri()); await p.until("typeof ready=='function'&&document.readyState=='complete'"); await p.js(f"ready({json.dumps(d)})")
        for i in [round(t * FPS) for t in times] if times else range(part * n // of, (part + 1) * n // of):
            await p.js(f"seek({i / FPS})"); r = await p.do("Page.captureScreenshot", format="jpeg", quality=93, optimizeForSpeed=True); (out / f"{i:05d}.jpg").write_bytes(base64.b64decode(r["data"]))
        assert not p.errors, p.errors


def picture(file):
    """A JPEG as a video picture. JPEG and video store brightness and colour differently, so both sides are named."""
    import av
    with av.open(str(file)) as j: return next(j.decode(video=0)).reformat(1920, 1080, format="yuv420p", src_colorspace="ITU601", dst_colorspace="ITU709", src_color_range="JPEG", dst_color_range="MPEG")
def video(c, crf):
    from fractions import Fraction
    v = c.add_stream("libx264", FPS, options=dict(crf=str(crf), preset="veryfast")); x = v.codec_context; x.width, x.height, x.pix_fmt = 1920, 1080, "yuv420p"; v.time_base = Fraction(1, FPS)
    x.color_range = x.colorspace = x.color_primaries = x.color_trc = 1; return v  # ordinary HD colours


def join(film, out):
    import wave, av
    from fractions import Fraction
    n = round(json.loads((film / "plan.json").read_text(encoding="utf-8"))["length"] * FPS); out.parent.mkdir(parents=True, exist_ok=True)
    with av.open(str(out), "w", options={"movflags": "faststart"}) as c, av.open(str(film / "sound.wav")) as s:
        v = video(c, 20)
        a = c.add_stream("aac", RATE); a.codec_context.layout = "stereo"; a.codec_context.bit_rate = 192000; sound = s.decode(audio=0); f = next(sound, None)
        pool = ThreadPoolExecutor(6); pictures = (p for a0 in range(0, n, 48) for p in pool.map(lambda i: picture(film / f"frames/{i:05d}.jpg"), range(a0, min(n, a0 + 48))))
        for i, pic in enumerate(pictures):
            pic.pts, pic.time_base, pic.pict_type = i, Fraction(1, FPS), 0; c.mux(v.encode(pic))  # 0: let the encoder choose, a JPEG calls itself a key frame
            while f is not None and f.time < (i + 1) / FPS: c.mux(a.encode(f)); f = next(sound, None)
        c.mux(v.encode()); c.mux(a.encode())


def uncut(film, out, scene="late"):
    import av
    from fractions import Fraction
    d = json.loads((film / scene / "take.json").read_text(encoding="utf-8")); t0 = d["marks"][0][0]; shots = [(t - t0, f) for t, f in d["shots"]]; sounds = [(s["at"] - t0, resample(np.frombuffer(base64.b64decode(s["pcm"]), "<f4"), s["rate"])) for s in d["sounds"]]
    n = int((max(a + len(x) / RATE for a, x in sounds) + 1.5) * FPS); mix = np.zeros(n * RATE // FPS, "f4")
    for a, x in sounds: i = int(a * RATE); x = level(x, .16); mix[i:i + len(x)] += x[:len(mix) - i]
    with av.open(str(out), "w", options={"movflags": "faststart"}) as c:
        v = video(c, 20)
        a = c.add_stream("aac", RATE); a.codec_context.layout = "mono"; k = -1; step = RATE // FPS
        for i in range(n):
            new = max([j for j, (t, _) in enumerate(shots) if t <= i / FPS], default=0)
            if new != k:
                k = new
                still = picture(film / scene / shots[k][1]).to_ndarray()
            f = av.VideoFrame.from_ndarray(still, format="yuv420p"); f.pts, f.time_base, f.color_range, f.colorspace = i, Fraction(1, FPS), 1, 1; c.mux(v.encode(f))
            s = av.AudioFrame.from_ndarray(mix[None, i * step:(i + 1) * step].copy(), format="fltp", layout="mono"); s.rate, s.pts, s.time_base = RATE, i * step, Fraction(1, RATE); c.mux(a.encode(s))
        c.mux(v.encode()); c.mux(a.encode())


def sounds(film, out, scenes=("late", "intime", "ask")):
    import av
    out.mkdir(parents=True, exist_ok=True)
    for f in scenes:
        for i, s in enumerate(json.loads((film / f / "take.json").read_text(encoding="utf-8"))["sounds"]):
            x = level(resample(np.frombuffer(base64.b64decode(s["pcm"]), "<f4"), s["rate"]), .12).astype("f4")
            with av.open(str(out / f"{f}-{i}.mp3"), "w") as c:
                a = c.add_stream("libmp3lame", RATE); a.codec_context.layout = "mono"; a.codec_context.bit_rate = 48000; a.codec_context.format = "fltp"
                fr = av.AudioFrame.from_ndarray(np.ascontiguousarray(x[None]), format="fltp", layout="mono"); fr.rate = RATE; c.mux(a.encode(fr)); c.mux(a.encode())


if __name__ == "__main__":
    what, film, *more = sys.argv[1:]; film = Path(film)
    if what == "slides": asyncio.run(slides(film))
    if what == "plan": plan(film)
    if what == "draw": asyncio.run(draw(film, int(more[0]), int(more[1])))
    if what == "look": asyncio.run(draw(film, 9, 1, [float(t) for t in more]))
    if what == "join": join(film, Path(more[0]))
    if what == "sounds": sounds(film, Path(more[0]))
    if what == "uncut": uncut(film, *map(Path, more[:1]), *more[1:])
