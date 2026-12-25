"""usage: python tts.py kokoro|tiny     Speaks the agent lines (naive and voice-ready) and the customer lines. CPU only.
Records time to the full clip per line; clips go to out/tts/<engine>/."""
import sys, os, time, json, numpy as np, soundfile as sf
sys.dont_write_bytecode = True
from common import AGENT, CUSTOMER
eng = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__)); out = f"{H}/out/tts/{eng}"; os.makedirs(out, exist_ok=True)
t0 = time.perf_counter()
if eng == "kokoro":
    import onnxruntime as ort, espeakng_loader
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    EspeakWrapper.set_library(espeakng_loader.get_library_path()); EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    from phonemizer import phonemize
    M = f"{H}/models/kokoro"; so = ort.SessionOptions(); so.intra_op_num_threads = 6
    S = ort.InferenceSession(f"{M}/onnx/model.onnx", so, providers=["CPUExecutionProvider"])
    V = json.load(open(f"{M}/tokenizer.json", encoding="utf-8"))["model"]["vocab"]
    names = {i.name for i in S.get_inputs()}; tok = "input_ids" if "input_ids" in names else "tokens"
    def say(text, voice):
        st = np.fromfile(f"{M}/voices/{voice}.bin", dtype=np.float32).reshape(-1, 1, 256)
        ph = phonemize(text, language="hi", backend="espeak", preserve_punctuation=True, with_stress=True, strip=True).replace("(en)","").replace("(hi)","")
        ids = [V[c] for c in ph if c in V]
        a = S.run(None, {tok: np.array([[0, *ids, 0]], np.int64), "style": st[len(ids)], "speed": np.array([1.0], np.float32)})[0]
        return a.squeeze(), 24000
    F, MALE = "hf_alpha", "hm_omega"
elif eng == "tiny":
    sys.path.insert(0, f"{H}/models/tiny-tts")
    from indic_tiny_tts.export.onnx_infer import TinyTTSOnnx
    T = TinyTTSOnnx.from_pretrained(f"{H}/models/tiny-tts", threads=6)
    def say(text, voice): return np.asarray(T.synthesize(text, voice=voice)), T.sample_rate
    F, MALE = "female", "male"
load = time.perf_counter() - t0; say("नमस्ते", F); rows = []
if "--confirm" in sys.argv:      # the haan / nahi replies, both voices
    from confirm_say import R
    import librosa
    os.makedirs(f"{H}/out/confirm", exist_ok=True)
    for k, r in enumerate(R):
        for v in (F, MALE):
            a, sr = say(r[0], v); a = librosa.effects.trim(librosa.resample(np.asarray(a, np.float32), orig_sr=sr, target_sr=16000), top_db=40)[0]; sf.write(f"{H}/out/confirm/{k:02}_{eng}-{v}.wav", a, 16000)
    sys.exit()
for kind, items in (("naive", [(i, a, F) for i, a, _ in AGENT]), ("ready", [(i, b, F) for i, _, b in AGENT]), ("cust", [(i, t, MALE) for i, t, _ in CUSTOMER])):
    for i, text, v in items:
        t = time.perf_counter()
        try: a, sr = say(text, v)
        except Exception as e: rows.append(dict(kind=kind, id=i, error=str(e)[:120])); continue
        dt = time.perf_counter() - t; f = f"{out}/{kind}_{i}.wav"; sf.write(f, a, sr)
        rows.append(dict(kind=kind, id=i, text=text, ms=round(dt*1000), audio_s=round(len(a)/sr, 2), file=f))
json.dump(rows, open(f"{out}/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
g = [r for r in rows if "ms" in r]; r1 = [r for r in g if r["kind"] == "ready"]
print(eng, "load", round(load, 1), "s |", len(g), "clips,", len(rows)-len(g), "errors", [r for r in rows if "error" in r][:2])
if r1: print("  ready lines: median", sorted(r["ms"] for r in r1)[len(r1)//2], "ms, slowest", max(r["ms"] for r in r1), "ms, speed", round(sum(r["audio_s"] for r in r1)*1000/sum(r["ms"] for r in r1), 1), "x real time")
