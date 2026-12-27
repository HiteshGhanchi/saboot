"""Turns the filmed call, the voices and web/stage.html into the demo video.

python web/tell.py plan FILM            works out the timing and mixes the sound
python web/tell.py draw FILM PART OF    photographs the stage, part PART of OF, so several can run at once
python web/tell.py join FILM OUT.mp4    needs `pip install av`
python web/tell.py sounds FILM web/sounds   the sounds of the calls, for the recorded calls on GitHub Pages; also needs av
python web/tell.py uncut FILM OUT.mp4   one call from start to end, nothing cut; also needs av
FILM holds the scenes from web/film.py and voice/ from web/voices.py. There is no music, only the phone ringing."""
import asyncio, base64, functools, json, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
sys.path[:0] = [".", "web", "evals"]; sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
FPS, RATE, ROOT = 25, 48000, Path(__file__).parents[1]


# ---------- sound ----------
def level(x, to=.1):
    loud = x[np.abs(x) > .012]; x = x * to / max(1e-4, np.sqrt(np.mean(loud ** 2))); return np.tanh(x * 1.1) / 1.1
def resample(x, rate): return np.interp(np.arange(int(len(x) * RATE / rate)) * rate / RATE, np.arange(len(x)), x).astype("f4")
def ringing(seconds): t = np.arange(int(seconds * RATE)) / RATE; return np.sin(2 * np.pi * 400 * t) * (1 + .6 * np.sin(2 * np.pi * 25 * t)) * (((t % 3) < .4) | (((t % 3) > .6) & ((t % 3) < 1.)))


# ---------- timing ----------
TRACE = dict(look=[1048, 560, 1.9], ring=[848, 494, 401, 143])  # where to look in the picture of the trace, which is 1280 wide


def plan(film):
    import soundfile as sf
    from story import FILMED, LINES
    said = {n: json.loads((film / f"voice/{n}.json").read_text(encoding="utf-8")) for n in LINES}; wav = {n: level(sf.read(film / f"voice/{n}.wav", dtype="float32")[0]) for n in LINES}
    take, t0, heard = {}, {}, {}
    for f in [*FILMED, "teach"]:
        take[f] = json.loads((film / f / "take.json").read_text(encoding="utf-8")); t0[f] = take[f]["marks"][0][0]
        heard[f] = [(s["at"] - t0[f], level(resample(np.frombuffer(base64.b64decode(s["pcm"]), "<f4"), s["rate"]), .105)) for s in take[f]["sounds"]]
        assert f not in FILMED or len(heard[f]) == len(FILMED[f]), f"the call {f} went differently: update FILMED in web/story.py"
    mark = lambda f, what: next(t - t0[f] for t, w in take[f]["marks"] if w.startswith(what))
    m, caps, sound, scenes, cuts, cams, fx = {}, [], [], [], [], [], []; now = .8

    def captions(text, start, seconds, who=None):
        """Each part of the English stays up for its share of the line."""
        parts = [p.strip() for p in text.split("|")]; size = sum(map(len, parts)); a = start
        for i, p in enumerate(parts):
            b = a + seconds * len(p) / size; caps.append(dict(a=a, b=b + (.15 if i == len(parts) - 1 else 0), text=p, **(dict(who=who) if who else {}))); a = b
    def say(n, gap=.35):
        nonlocal now; now += gap; m[n] = now; sound.append((now, wav[n])); d = said[n]["seconds"]; captions(LINES[n], now, d); now += d
    def part(n, k): h = LINES[n].split("|"); return m[n] + said[n]["seconds"] * sum(map(len, h[:k])) / sum(map(len, h))
    def scene(name, start): scenes and scenes[-1].__setitem__(2, start); scenes.append([name, start, 0])
    def show(f, source, seconds=None, speed=1.): cuts.append([now, f, source, speed]); return seconds
    def hold(): c = cuts[-1]; cuts.append([now, c[1], c[2] + (now - c[0]) * c[3], 0])
    def look(*to, at=0): cams.append([now + at, *to])
    def hear(f, i, gap=.3, until=None, parts=None, skip=0., text=None):
        """One line of a call at its real speed. What was waiting time before it is left out."""
        nonlocal now; now += gap; a, x = heard[f][i]; a, x = a + skip, x[int(skip * RATE):]; full = len(x) / RATE; n = min(until or full, full); x = x[:int(n * RATE)].copy(); k = min(len(x), int(.08 * RATE)); x[-k:] *= np.linspace(1, 0, k)
        lead = min(gap, .25); cuts.append([now - lead, f, a - lead, 1]); sound.append((now, x)); who, all_ = FILMED[f][i]; captions(text or "|".join(all_.split("|")[:parts]), now, n, who); m[f"{f}{i}"] = now; now += n
    def pause(line, after, need=.22):
        """Where the voice takes a breath, so a long line can end there."""
        f, i = line; x = heard[f][i][1]; e = np.array([np.sqrt(np.mean(x[j:j + 480] ** 2)) for j in range(0, len(x) - 480, 480)]) < .006; run = 0
        for j, quiet in enumerate(e):
            run = run + 1 if quiet and j * .01 >= after else 0
            if run * .01 >= need: return j * .01 - need / 2
        raise ValueError(f"no pause in {line} after {after}")
    WHOLE, PHONE, CHECKS, BOTH = (800, 450, 1.), (629, 478, 1.5), (1180, 540, 1.5), (960, 490, 1.32)

    scene("logo", 0); m["logo"] = .3; m["saboot"] = 1.2; say("n04", 0); m["means"] = part("n04", 1) - .5
    now += .3; scene("film", now); m["film"] = now; look(*WHOLE); show("late", .6); now += 1.9; look(*PHONE, at=-.6)
    ring = now; cuts.append([now, "late", mark("late", "call") + .85, 1]); now += 1.5; hear("late", 0, .05, 3.6, 1); hold(); caps[-1]["text"] = "Hello, I'm Saboot, an AI assistant."
    hear("late", 1, .35); look(*BOTH, at=.2); hear("late", 2, .35); hold()
    hear("late", 3, .25, pause(("late", 3), 11.5), 2); hold(); now += .5
    now += .3; scene("how", now); m["how"] = now; say("h1", .1)
    for h in ("h2", "h3", "h4", "h5", "h6"): say(h, .3)
    m.update(rows=part("h4", 1), last=part("h5", 1), proof=part("h6", 1))
    now += .3; scene("policy", now); m["policy"] = now; say("p1", .2); m.update(watch=part("p1", 1), food=part("p1", 2))
    now += .3; scene("film", now); look(*WHOLE); cuts.append([now, "intime", .1, .8]); say("n08", .1); look(*PHONE); hear("intime", 1, .3); look(*BOTH, at=.1); hear("intime", 3, .25, skip=pause(("intime", 3), 8.) + .05, text="So a return is possible."); look(*PHONE); hear("intime", 4, .2, pause(("intime", 4), 8.), text="Shall I request a pickup for the sneakers? You get ₹1,799 after they come back and are checked."); hear("intime", 5, .25); hear("intime", 6, .3, pause(("intime", 6), 1.2)); caps[-1]["text"] = "The pickup request is booked."; hold(); now += .3
    now += .3; look(*WHOLE); cuts.append([now, "ask", 1.6, 1]); say("n10", .1); look(*PHONE); hear("ask", 1, .3); hear("ask", 2, .3); hold(); now += .1

    now += .3; m["teach"] = now; T = lambda w: mark("teach", w); FORM, LIST = (800, 420, 1.3), (800, 480, 1.6)
    look(*FORM); a, b = T("write 0") - 1, T("check 0"); d = said["n12"]["seconds"] + .6; cuts.append([now, "teach", a, (b - a) / d]); say("n12", .3); now += .3
    look(*LIST); a, b = T("check 0"), T("verdict 0"); cuts.append([now, "teach", a, (b - a) / 1.2]); now += 1.2; cuts.append([now, "teach", b + 2.2, 0]); say("n13", .1); now += .5
    a, b = T("write 1"), T("verdict 1"); d = said["n14"]["seconds"] - .6; cuts.append([now, "teach", a, (b - a) / d]); look(*FORM); say("n14", .1); now -= .5; look(*LIST); cuts.append([now, "teach", b + 1.5, (T("approved") + 1.5 - b - 1.5) / 1.6]); now += 1.7
    look(*WHOLE); cuts.append([now, "again", 1.8, 1]); say("n15", .1); look(*PHONE); hear("again", 1, .3); hear("again", 2, .3); hold(); say("n16", .3); m["film_end"] = now

    now += .3; scene("trace", now); m["trace"] = now; say("n17", .2); m["heard"] = part("n17", 1)
    now += .3; scene("fix", now); m["fix"] = now; say("n18", .2); m.update(fixed=part("n18", 2) + .4, second=part("n18", 1))
    now += .3; scene("phones", now); m["phones"] = now; say("n19", .2); m["number"] = m["n19"] + .8; now += .5
    now += .3; scene("end", now); m["end"] = now; say("n20", .2); m["proves"] = m["n20"] + said["n20"]["seconds"] * .55; now += 1.9; scenes[-1][2] = now
    cuts = [[a, cuts[i + 1][0] if i + 1 < len(cuts) else 1e9, *c] for i, (a, *c) in enumerate(cuts)]; cams.sort(); length = round(now * FPS) / FPS; voices = np.zeros(int(length * RATE))
    for a, x in [*sound, (ring, ringing(1.3) * .05), (m["phones"] + .1, ringing(1.) * .03)]: i = int(a * RATE); x = x[:len(voices) - i]; voices[i:i + len(x)] += x
    mix = np.tanh(voices * 1.5); mix *= .92 / np.abs(mix).max(); sf.write(film / "sound.wav", np.stack([mix, mix], 1).astype("f4"), RATE)
    shots = {f: [[t - t0[f], f"/{(film / f / x).as_posix()}"] for t, x in take[f]["shots"]] for f in take}
    from saboot.core.speech import P
    from saboot.core.policy import VERSIONS
    rules = [r for r in VERSIONS[4].values() if isinstance(r, dict)]
    after = P["CONSENT.replacement"][0].format(amount="₹1,499", item="kettle").split(" हाँ कर दो")[0]
    (film / "plan.json").write_text(json.dumps(dict(length=length, m=m, caps=caps, scenes=scenes, cuts=cuts, cam=cams, trace=TRACE, after=after, rules=rules, film=shots), ensure_ascii=False), encoding="utf-8")
    stamp = lambda t: f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{int(t % 60):02d},{int(t % 1 * 1000):03d}"
    (film / "captions.srt").write_text("\n".join(f"{i}\n{stamp(max(0, c['a']))} --> {stamp(c['b'])}\n{(c['who'] + ': ' if 'who' in c else '') + c['text']}\n" for i, c in enumerate(caps, 1)), encoding="utf-8")
    print(f"{int(length // 60)}:{length % 60:04.1f}", " ".join(f"{n}={a:.1f}" for n, a, _ in scenes)); assert 120 <= length < 180, "the guide asks for 2 to 3 minutes"


# ---------- picture ----------
async def draw(film, part, of, times=None):
    import http.server
    from film import chrome
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT))); threading.Thread(target=server.serve_forever, daemon=True).start()
    d = json.loads((film / "plan.json").read_text(encoding="utf-8")); n = round(d["length"] * FPS); out = film / ("look" if times else "frames"); out.mkdir(exist_ok=True)
    async with chrome(out, 9340 + part, 1920, 1080) as p:
        await p.do("Page.navigate", url=f"http://127.0.0.1:{server.server_port}/web/stage.html"); await p.until("typeof ready=='function'&&document.readyState=='complete'"); await p.js(f"ready({json.dumps(d)})")
        for i in [round(t * FPS) for t in times] if times else range(part * n // of, (part + 1) * n // of):
            await p.js(f"seek({i / FPS})"); r = await p.do("Page.captureScreenshot", format="jpeg", quality=93, optimizeForSpeed=True); (out / f"{i:05d}.jpg").write_bytes(base64.b64decode(r["data"]))
        assert not p.errors, p.errors
    server.shutdown()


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
    if what == "plan": plan(film)
    if what == "draw": asyncio.run(draw(film, int(more[0]), int(more[1])))
    if what == "look": asyncio.run(draw(film, 9, 1, [float(t) for t in more]))
    if what == "join": join(film, Path(more[0]))
    if what == "sounds": sounds(film, Path(more[0]))
    if what == "uncut": uncut(film, *map(Path, more[:1]), *more[1:])
