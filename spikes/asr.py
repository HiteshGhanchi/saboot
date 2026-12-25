"""usage: python asr.py maya|srota|nemotron [lookahead]     Transcribes the shared clip list on the GPU. Score with score.py."""
import sys, os, time, json, numpy as np, soundfile as sf, torch
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
m = sys.argv[1]; look = int(sys.argv[2]) if len(sys.argv) > 2 else None; H = os.path.dirname(os.path.abspath(__file__)); TAG = os.environ.get("CLIPS", ""); LIST = f"{H}/out/{TAG or 'clips/manifest'}.json"; P = f"{H}/models/{m}"
J = [(c["n"], sf.read(c["file"], dtype="float32")[0]) for c in json.load(open(LIST, encoding="utf-8"))]
t0 = time.perf_counter()
from transformers import AutoProcessor
proc = AutoProcessor.from_pretrained(P)
if m == "nemotron":
    from transformers import AutoModelForRNNT
    M = AutoModelForRNNT.from_pretrained(P, dtype=torch.float16).to("cuda").eval()
    if look is not None: proc.set_num_lookahead_tokens(look); print("streaming latency", proc.streaming_latency_ms, "ms")
    def hear(a):
        x = proc(a, sampling_rate=16000, language="hi-IN", return_tensors="pt", padding=True).to("cuda", torch.float16)      # a = list of clips
        o = M.generate(**x, return_dict_in_generate=True); return proc.batch_decode(o.sequences, skip_special_tokens=True)
else:
    from transformers import AutoModelForMultimodalLM
    M = AutoModelForMultimodalLM.from_pretrained(P, dtype=torch.float16).to("cuda").eval()
    def hear(a):
        kw = dict(language=["Hindi"]*len(a), prompt=["style: mixed"]*len(a)) if m == "maya" else {}   # Srota was trained without a language hint
        x = proc.apply_transcription_request(audio=a, **kw).to(M.device, M.dtype)
        o = M.generate(**x, max_new_tokens=200, do_sample=False); return proc.decode(o[:, x["input_ids"].shape[1]:], return_format="transcription_only")
name = m + (f"-{look}" if look is not None else "") + (f"_{TAG}" if TAG else ""); F = f"{H}/out/asr_{name}.part.jsonl"      # one line per clip, so a stop loses nothing
B = 8      # accuracy runs in batches; speed is timed on 12 single customer turns, because launching one token at a time from Python is what costs time here
R = {r["n"]: r for r in map(json.loads, open(F, encoding="utf-8"))} if os.path.exists(F) else {}; A = dict(J); todo = sorted((n for n in A if n not in R), key=lambda n: len(A[n]))
C = {c["n"]: c for c in json.load(open(LIST, encoding="utf-8"))}; single = [n for n in A if C[n]["set"] == "turns"][:12]
with torch.inference_mode(), open(F, "a", encoding="utf-8") as out:
    hear([J[0][1]]); load_s = time.perf_counter() - t0; torch.cuda.reset_peak_memory_stats()
    for i in range(0, len(todo), B):
        q = todo[i:i+B]
        for n, h in zip(q, hear([A[n] for n in q]), strict=True): R[n] = dict(n=n, sec=round(len(A[n])/16000, 2), ms=None, hyp=h); out.write(json.dumps(R[n], ensure_ascii=False)+"\n")
        out.flush()
    diff = 0
    for n in single:
        t = time.perf_counter(); h = hear([A[n]])[0]; R[n]["ms"] = round((time.perf_counter()-t)*1000); diff += h.split() != R[n]["hyp"].split()
if TAG: json.dump({str(n): R[n]["hyp"] for n in R}, open(f"{H}/out/text_{name}.json", "w", encoding="utf-8"), ensure_ascii=False)      # what confirm.py reads
json.dump([R[n] for n in sorted(R)], open(f"{H}/out/asr_{name}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{name}: load {load_s:.0f}s, GPU {torch.cuda.max_memory_allocated()/1e9:.2f} GB, {len(R)} clips; text differs single vs batch on {diff}/{len(single)}")
