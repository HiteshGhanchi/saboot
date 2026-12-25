"""Smart Turn on the hesitation clips: would it reply 200 ms into the pause, and does it notice the real end?"""
import json, glob, sys, numpy as np, soundfile as sf, onnxruntime as ort
sys.stdout.reconfigure(encoding="utf-8")
from transformers import WhisperFeatureExtractor
fe = WhisperFeatureExtractor(chunk_length=8); S = ort.InferenceSession(glob.glob("models/smart-turn/**/*.onnx", recursive=True)[0], providers=["CPUExecutionProvider"])
def p(a):
    a = np.concatenate([a, np.zeros(3200, np.float32)])[-128000:]; a = np.pad(a, (128000-len(a), 0))
    f = fe(a, sampling_rate=16000, return_tensors="np", padding="max_length", max_length=128000, truncation=True, do_normalize=True).input_features.astype(np.float32); return float(S.run(None, {S.get_inputs()[0].name: f})[0].reshape(-1)[0])
M = json.load(open("out/clips/manifest.json", encoding="utf-8")); u = []; d = []
for m in M:
    if m["set"] == "pause": a = sf.read(m["file"], dtype="float32")[0]; u.append((m["id"], m["voice"], p(a[:int(m["pause_start"]*16000)]))); d.append(p(a))
done = [p(sf.read(m["file"], dtype="float32")[0]) for m in M if m["set"] == "cases"]
print("would reply during hesitation:", sum(x[2] > .5 for x in u), "/", len(u), " | end noticed:", sum(x > .5 for x in d), "/", len(d), " | complete case lines noticed:", sum(x > .5 for x in done), "/", len(done))
print([(a, b, round(c, 2)) for a, b, c in u])
