"""Turns the filmed call, the voices and web/stage.html into the demo video.

python web/tell.py plan FILM            works out the timing and mixes the sound
python web/tell.py draw FILM PART OF    photographs the stage, part PART of OF, so several can run at once
python web/tell.py join FILM OUT.mp4    needs `pip install av`
python web/tell.py uncut FILM OUT.mp4   the same call from start to end, nothing cut; also needs av
FILM holds call/ and console/ from web/film.py and voice/ from web/voices.py."""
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
def note(f, seconds, soft=1.):
    """A felt piano: a few partials that die away, higher ones sooner."""
    t = np.arange(int(seconds * RATE)) / RATE; x = sum(a * np.sin(2 * np.pi * f * n * (1 + .0004 * n * n) * t) * np.exp(-t * (1.1 + .9 * n) * (f / 260) ** .35) for n, a in ((1, 1), (2, .42 * soft), (3, .2 * soft), (4, .08 * soft)))
    return x * np.minimum(1, t / .006) * np.minimum(1, (seconds - t) / .3)
def pad(freqs, seconds, attack=1.4):
    t = np.arange(int(seconds * RATE)) / RATE; x = sum(np.sin(2 * np.pi * f * d * t + p) * a for f in freqs for d, p, a in ((1, 0, 1), (1.003, 1, .8), (.997, 2, .8), (2.001, 3, .22))) / len(freqs)
    return x * np.minimum(1, t / attack) * np.minimum(1, (seconds - t) / 1.6) * (1 + .12 * np.sin(2 * np.pi * .21 * t))
hz = lambda n: 440 * 2 ** ((n - 69) / 12)
def noise(seconds, seed=1): return np.random.default_rng(seed).standard_normal(int(seconds * RATE))
def smooth(x, n): c = np.cumsum(np.r_[np.zeros(n), x]); return (c[n:] - c[:-n]) / n
def thud(): t = np.arange(int(1.2 * RATE)) / RATE; return np.sin(2 * np.pi * (46 * t + 9 * (1 - np.exp(-t * 18)))) * np.exp(-t * 5) + smooth(noise(1.2), 40) * np.exp(-t * 30) * 2
def whoosh(): t = np.linspace(0, 1, int(.7 * RATE)); return smooth(noise(.7, 3), 24) * np.sin(np.pi * t) ** 3 * 2
def tick(): t = np.arange(int(.08 * RATE)) / RATE; return np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 90) + .5 * np.sin(2 * np.pi * 700 * t) * np.exp(-t * 60)
def ringing(seconds): t = np.arange(int(seconds * RATE)) / RATE; return np.sin(2 * np.pi * 400 * t) * (1 + .6 * np.sin(2 * np.pi * 25 * t)) * (((t % 3) < .4) | (((t % 3) > .6) & ((t % 3) < 1.)))


def music(length, m):
    x = np.zeros(int((length + 4) * RATE)); put = lambda at, s, g: x.__setitem__(slice(int(at * RATE), int(at * RATE) + len(s)), x[int(at * RATE):int(at * RATE) + len(s)] + s[:len(x) - int(at * RATE)] * g)
    def play(a, b, chords, bar=3.2, g=1., arp=True, low=True):
        i, t = 0, a
        while t < b - .2:
            c, n = chords[i % len(chords)], min(bar, b - t); put(t, pad([hz(k) for k in c], n + 1.4), .05 * g)
            if low: put(t, note(hz(c[0] - 12), 3), .10 * g)
            if arp:
                for j, k in enumerate((c[0], c[2], c[1] + 12, c[2], c[0] + 12, c[2], c[1] + 12, c[2])):
                    at = t + j * bar / 8
                    if at < b: put(at, note(hz(k + 12), 2.4, .7), .055 * g * (1.15 if j == 0 else .85))
            i, t = i + 1, t + bar
    Am, F, Dm, E, C, G = (57, 60, 64), (53, 57, 60), (50, 53, 57), (52, 56, 59), (48, 52, 55), (55, 59, 62)
    play(.3, m["b01"], [Am, F], 3.6, .9, arp=False)
    for i, k in enumerate((76, 72, 71, 69, 72, 64)): put(.8 + i * 1.55, note(hz(k), 3.5, .5), .085)
    play(m["n03"], m["b02"], [Dm, E], 3., .9, arp=False)
    put(m["n05"], pad([hz(45), hz(52)], m["turn"] - m["n05"] + 1), .06)
    play(m["turn"], m["logo"], [F, G], (m["logo"] - m["turn"]) / 2, 1.1, arp=False)
    play(m["logo"], m["call"], [C, G], (m["call"] - m["logo"]) / 2, 1.35)
    play(m["call"], m["n11"], [C, Am, F, G], 3.2, .62)              # stays out of the way of the call
    put(m["n11"], pad([hz(45)], m["ask"] - m["n11"] + .6), .07)     # then nothing at all: the question, and the answer
    play(m["n12"], m["trace"], [F, C], max(1.8, (m["trace"] - m["n12"]) / 2), 1.2, arp=False)
    play(m["trace"], m["fix"], [Am, F, C, G], 3.2, .8); play(m["fix"], m["fixed"], [Am, E], 3.2, .75, arp=False); play(m["fixed"], m["proof"], [F, G, C, G], 3.2, .85)
    play(m["proof"], m["end"], [F, C, G, Am], 3., 1.1); play(m["end"], length - 3, [F, G], 2.2, 1.35)
    for k in (36, 48, 55, 60, 64, 72): put(length - 3, note(hz(k), 5), .11)
    put(length - 3, pad([hz(48), hz(55), hz(64)], 4, .3), .06)
    tail = np.stack([noise(2.6, s) * np.exp(-np.arange(int(2.6 * RATE)) / RATE * 2.6) for s in (5, 6)]); size = 1 << int(np.ceil(np.log2(len(x) + tail.shape[1])))  # a room around it
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(tail, size), size)[:, :len(x)]; wet *= np.std(x) / np.std(wet); return x + wet * .55


# ---------- timing ----------
def plan(film):
    import soundfile as sf
    from saboot.core.speech import P
    from story import CALL, LINES, OTHER_IN_ENGLISH
    said = {n: json.loads((film / f"voice/{n}.json").read_text(encoding="utf-8")) for n in LINES}; wav = {n: level(sf.read(film / f"voice/{n}.wav", dtype="float32")[0]) for n in LINES}
    take = json.loads((film / "call/take.json").read_text(encoding="utf-8")); t0 = take["marks"][0][0]; heard = [(s["at"] - t0, level(resample(np.frombuffer(base64.b64decode(s["pcm"]), "<f4"), s["rate"]), .105)) for s in take["sounds"]]
    assert len(heard) == len(CALL), "the call went differently: update CALL in web/story.py"
    m, caps, sound, scenes, cuts, cams, rings, fx = {}, [], [], [], [], [], [], []; now = .9

    def say(n, gap=.35):
        nonlocal now; now += gap; m[n] = now; sound.append((now, wav[n], 1.)); d = said[n]; script = d["text"].split(); times = [w[1] for w in d["words"]]
        if n in OTHER_IN_ENGLISH: caps.append(dict(a=now, b=now + d["seconds"] + .15, who="Agent", text=OTHER_IN_ENGLISH[n]))
        else:
            assert len(script) == len(times), (n, len(script), len(times)); words = []
            for w, t in zip(script, times):  # "A G I" is spelled out for the voice only
                if words and len(w.strip(".,")) == 1 and w[0].isupper() and words[-1][0] in ("A", "AG"): words[-1][0] += w
                else: words.append([w, now + t])
            clauses = [[]]
            for i, w in enumerate(words):
                clauses[-1].append(w); rest = len(words) - i - 1
                if rest and (w[0][-1] in ".?" or (w[0][-1] == "," and len(clauses[-1]) >= 4 and rest > 2 and words[i + 1][0][-1] not in ".?")): clauses.append([])
            groups = [[c[int(k)] for k in part] for c in clauses for part in np.array_split(np.arange(len(c)), -(-len(c) // 8))]
            for i, g in enumerate(groups): caps.append(dict(a=g[0][1] - .08, b=groups[i + 1][0][1] - .08 if i + 1 < len(groups) else now + d["seconds"] + .1, words=g))
        now += d["seconds"]
    def at(n, word, nth=0): return m[n] + [w for w in said[n]["words"] if w[0].lower().strip(".,?!।") == word][nth][1]
    def scene(name, start): scenes and scenes[-1].__setitem__(2, start); scenes.append([name, start, 0])
    def hear(i, gap=.35, seconds=None, look=None, drop=""):
        """One line of the call, at its real speed. What was waiting time before it is left out."""
        nonlocal now; now += gap; a, x = heard[i]; n = len(x) / RATE if seconds is None else seconds; x = x[:int(n * RATE)].copy(); k = min(len(x), int(.08 * RATE)); x[-k:] *= np.linspace(1, 0, k)
        lead = min(gap, .3); cuts.append([now - lead, now + n, a - lead, 0]); sound.append((now, x, 1.)); who, text = CALL[i]; caps.append(dict(a=now, b=now + n + .1, who=who, text=text.replace(drop, "").strip()))
        if look: cams.append([now + .25, *look])
        now += n
    def hold(): cuts.append([now, 1e9, cuts[-1][2] + now - cuts[-1][0], 1])

    scene("arrive", 0); say("n01"); m["broken"] = at("n01", "broken")
    now += .5; scene("phone", now); m["phone"] = now; say("n02", .25); say("b01", .3); m.update(kal=at("b01", "कल"), paisa=at("b01", "पैसा"), pakka=at("b01", "पक्का"))
    now += .5; scene("days", now); say("n03", .25); m["days"] = [m["n03"] + i * .42 for i in range(9)]; say("n04", max(.4, m["days"][-1] + .5 - now))
    now += .3; scene("denied", now); say("b02", .15); m["record"] = at("b02", "record"); say("n05", .9); m.update(easy=at("n05", "easy"), impossible=at("n05", "impossible"))
    now += .9; scene("turn", now); m["turn"] = now; say("n06", .4); m["cannot"] = at("n06", "cannot")
    now += .3; scene("logo", now); m["logo"] = now; say("n07", .5); m.update(saboot=at("n07", "saboot"), means=at("n07", "means"))
    now += .7; scene("call", now); m["call"] = now; cuts.append([now, 1e9, 1.9, 1]); cams.append([now, 800, 450, 1.]); say("n08", .4)
    hear(0, .4, 3.75, (680, 330, 1.75)); hear(1, .45, look=(760, 330, 1.75)); hear(2, .5); hear(3, .1); hold(); say("n09", .3)
    c = at("n09", "claim"); cams.append([m["n09"] + 1.6, 1290, 330, 2.1]); rings.append([c - .5, now + .3, 1140, 252, 345, 50])
    hear(5, .5, look=(700, 520, 1.7)); hear(6, .4, look=(760, 560, 1.7)); hear(7, .55, 7.6, (740, 640, 1.7), "Please say yes, or no."); hold(); say("n10", .25); rings.append([at("n10", "exact") - .1, at("n10", "waits") - .2, 372, 660, 612, 122])
    hear(8, .5); hear(9, .6, look=(700, 560, 1.6)); cams.append([now - 2.9, 1290, 330, 2.1]); rings.append([now - 1.9, now + .5, 1140, 195, 350, 108]); hold(); say("n11", .8)
    now += .6; m["ask"] = now; hear(12, .1, look=(760, 660, 1.95)); hear(13, .85, look=(690, 690, 1.95)); hold(); rings.append([now - 2.6, now + .4, 372, 690, 612, 92]); say("n12", .6)
    now += .8; scene("trace", now); m["trace"] = now; say("n13", .3); m["right"] = at("n13", "right")
    now += .4; scene("how", now); m["how"] = now; say("n14", .3); m.update(understands=at("n14", "understands"), never=at("n14", "never"), cannot2=at("n14", "cannot"))
    now += .5; scene("fix", now); m["fix"] = now; say("n15", .35); m.update(fixed=at("n15", "fixed") - .1, same=at("n15", "same"))
    now += .5; scene("person", now); m["person"] = now; x = heard[14][1]; caps.append(dict(a=now + .3, b=now + .4 + len(x) / RATE, who="You", text=CALL[14][1])); sound.append((now + .3, x, 1.)); now += .3 + len(x) / RATE; say("n16", .35)
    now += .6; scene("proof", now); m["proof"] = now; say("n17", .4); m["refund2"] = at("n17", "refund") - .2
    now += .6; scene("end", now); m["end"] = now; say("n18", .3); m["proves"] = m["n18"] + said["n18"]["words"][3][1]; now += 4.2; scenes[-1][2] = now
    for i, k in enumerate(cuts): k[1] = cuts[i + 1][0] if i + 1 < len(cuts) else 1e9
    cams.sort(); length = round(now * FPS) / FPS; after = P["CONSENT.replacement"][0].format(amount="₹1,499", item="kettle").split(" हाँ कर दो")[0]
    fx += [(m["broken"], thud(), .5), (m["phone"] + .1, ringing(m["b01"] - m["phone"] - .5), .05), (m["record"], thud(), .4), (m["pakka"], whoosh(), .12), (m["turn"], whoosh(), .3), (m["logo"], whoosh(), .3), (m["call"], whoosh(), .25), (m["n12"], thud(), .3), (m["trace"], whoosh(), .2), (m["how"], whoosh(), .15), (m["fix"], whoosh(), .15), (m["end"], whoosh(), .25)] + [(d, tick(), .22) for d in m["days"]]
    for d, k in ((m["fixed"], 79), (m["fixed"] + .13, 84), (m["proves"], 84)): fx.append((d, note(hz(k), 1.6), .16))

    voices = np.zeros(int(length * RATE)); rest = music(length, m)[:, :len(voices)]
    for a, x, g in sound: i = int(a * RATE); x = x[:len(voices) - i]; voices[i:i + len(x)] += x * g
    talk = smooth(np.r_[np.zeros(RATE // 4), (smooth(np.abs(voices), 2400) > .006).astype("f4"), np.zeros(RATE // 4)], RATE // 2)[RATE // 2:][:len(voices)]; talk = np.r_[talk, np.zeros(len(voices) - len(talk))]
    rest = rest * (.09 / np.sqrt(np.mean(rest ** 2))) * (1 - .66 * np.clip(talk * 1.6, 0, 1))
    clock = np.arange(len(voices)) / RATE; rest = rest * np.interp(clock, [m["ask"] - 1.1, m["ask"] - .45, m["n12"] - .1, m["n12"]], [1, 0, 0, 1])  # the question and its answer get silence
    for a, x, g in fx: i = int(a * RATE); x = x[:len(voices) - i]; rest[:, i:i + len(x)] += x * g
    mix = voices * 1.5 + rest * .8; mix *= np.minimum(1, (length - np.arange(len(voices)) / RATE) / 1.2); mix = np.tanh(mix / max(1, np.abs(mix).max() / 1.4)); mix *= .92 / np.abs(mix).max(); sf.write(film / "sound.wav", mix.T.astype("f4"), RATE)

    env = {n: [float(np.sqrt(np.mean(wav[n][i:i + RATE // 25] ** 2)) * 7) for i in range(0, len(wav[n]), RATE // 25)] for n in OTHER_IN_ENGLISH}
    def shots(part): d = json.loads((film / part / "take.json").read_text(encoding="utf-8")); return [[t - d["marks"][0][0], f"/{(film / part / f).as_posix()}"] for t, f in d["shots"]]
    (film / "plan.json").write_text(json.dumps(dict(length=length, m=m, caps=caps, scenes=scenes, cuts=cuts, cam=cams, rings=rings, env=env, after=after, film=dict(call=shots("call"), console=shots("console"))), ensure_ascii=False), encoding="utf-8")
    stamp = lambda t: f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{int(t % 60):02d},{int(t % 1 * 1000):03d}"
    (film / "captions.srt").write_text("\n".join(f"{i}\n{stamp(max(0, c['a']))} --> {stamp(c['b'])}\n{c['who'] + ': ' + c['text'] if 'who' in c else ' '.join(w[0] for w in c['words'])}\n" for i, c in enumerate(caps, 1)), encoding="utf-8")
    print(f"{int(length // 60)}:{length % 60:04.1f}", " ".join(f"{n}={a:.1f}" for n, a, _ in scenes)); assert 120 <= length <= 180, "the guide asks for 2 to 3 minutes"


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


def uncut(film, out):
    import av
    from fractions import Fraction
    d = json.loads((film / "call/take.json").read_text(encoding="utf-8")); t0 = d["marks"][0][0]; shots = [(t - t0, f) for t, f in d["shots"]]; sounds = [(s["at"] - t0, resample(np.frombuffer(base64.b64decode(s["pcm"]), "<f4"), s["rate"])) for s in d["sounds"]]
    n = int((max(a + len(x) / RATE for a, x in sounds) + 1.5) * FPS); mix = np.zeros(n * RATE // FPS, "f4")
    for a, x in sounds: i = int(a * RATE); x = level(x, .16); mix[i:i + len(x)] += x[:len(mix) - i]
    with av.open(str(out), "w", options={"movflags": "faststart"}) as c:
        v = video(c, 20)
        a = c.add_stream("aac", RATE); a.codec_context.layout = "mono"; k = -1; step = RATE // FPS
        for i in range(n):
            new = max([j for j, (t, _) in enumerate(shots) if t <= i / FPS], default=0)
            if new != k:
                k = new
                still = picture(film / "call" / shots[k][1]).to_ndarray()
            f = av.VideoFrame.from_ndarray(still, format="yuv420p"); f.pts, f.time_base, f.color_range, f.colorspace = i, Fraction(1, FPS), 1, 1; c.mux(v.encode(f))
            s = av.AudioFrame.from_ndarray(mix[None, i * step:(i + 1) * step].copy(), format="fltp", layout="mono"); s.rate, s.pts, s.time_base = RATE, i * step, Fraction(1, RATE); c.mux(a.encode(s))
        c.mux(v.encode()); c.mux(a.encode())


if __name__ == "__main__":
    what, film, *more = sys.argv[1:]; film = Path(film)
    if what == "plan": plan(film)
    if what == "draw": asyncio.run(draw(film, int(more[0]), int(more[1])))
    if what == "look": asyncio.run(draw(film, 9, 1, [float(t) for t in more]))
    if what == "join": join(film, Path(more[0]))
    if what == "uncut": uncut(film, Path(more[0]))
