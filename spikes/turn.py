"""Does the open end-of-turn model know when a Hinglish speaker has finished? CPU only.
finished = real clips with trailing silence cut to 200 ms. unfinished = the same clips cut inside a phrase: a short dip between words with no real pause (>= 120 ms) nearby, plus 200 ms.
Version 1 cut at the quietest middle point, which was often a true sentence end, so its labels were wrong.
Still rough: benchmark clips can themselves stop mid-thought, so "finished" is only trusted for the support line."""
import os, glob, io, time, random, json, sys, numpy as np, soundfile as sf, librosa, onnxruntime as ort, pyarrow.parquet as pq
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from transformers import WhisperFeatureExtractor
H = os.path.dirname(os.path.abspath(__file__)); fe = WhisperFeatureExtractor(chunk_length=8)
so = ort.SessionOptions(); so.intra_op_num_threads = 2
S = ort.InferenceSession(glob.glob(f"{H}/models/smart-turn/**/*.onnx", recursive=True)[0], so, providers=["CPUExecutionProvider"])
def load(x):
    a, sr = sf.read(x, dtype="float32"); a = a.mean(1) if a.ndim > 1 else a
    a = librosa.resample(a, orig_sr=sr, target_sr=16000) if sr != 16000 else a
    return librosa.effects.trim(a, top_db=35)[0]
def p(a):
    a = np.concatenate([a, np.zeros(3200, np.float32)])[-128000:]; a = np.pad(a, (128000-len(a), 0)); t = time.perf_counter()
    f = fe(a, sampling_rate=16000, return_tensors="np", padding="max_length", max_length=128000, truncation=True, do_normalize=True).input_features.astype(np.float32)
    return float(S.run(None, {S.get_inputs()[0].name: f})[0].reshape(-1)[0]), 1000*(time.perf_counter()-t)
def cuts(a):
    h = 160; e = 20*np.log10(np.sqrt(np.convolve(np.square(a), np.ones(480)/480, "same")[::h])+1e-6); top = np.percentile(e, 95); quiet = e < top-30
    runs = []; k = 0
    while k < len(quiet):
        if quiet[k]:
            q = k
            while k < len(quiet) and quiet[k]: k += 1
            if k-q >= 12: runs.append((q, k))
        k += 1
    good = [k for k in range(max(80, int(.15*len(e))), int(.85*len(e))) if e[k] < top-12 and e[k] == e[max(0,k-8):k+9].min() and all(k < q-25 or k > r+45 for q, r in runs)]
    return [a[:k*h] for k in random.Random(len(a)).sample(good, min(2, len(good)))]
T = pq.read_table(f"{H}/data/golden/data/golden/v1/splits/hinglish_clean.parquet"); ac = next(c for c in ("audio","bytes","flac") if c in T.column_names)
def g(i): b = T[ac][i].as_py(); return load(io.BytesIO(b["bytes"] if isinstance(b, dict) else b))
sets = {"support line": [load(f) for f in glob.glob(f"{H}/data/ecom/*.wav")], "benchmark": [x for x in map(g, random.Random(7).sample(range(len(T)), 80)) if 24000 < len(x) < 190000]}
ms = []; out = {}
for k, A in sets.items():
    d = [p(a) for a in A]; u = [p(c) for a in A for c in cuts(a)]; ms += [x[1] for x in d+u]
    out[k] = dict(n=len(A), finished_scores=[round(x[0], 3) for x in d], unfinished_scores=[round(x[0], 3) for x in u])
    for th in (.3, .5, .7): print(f"{k:13} threshold {th}: finished recognised {sum(x[0] > th for x in d)}/{len(d)}, would interrupt mid-sentence {sum(x[0] > th for x in u)}/{len(u)}")
print("median", round(np.median(ms)), "ms on CPU"); json.dump(out, open(f"{H}/out/turn.json", "w"))
