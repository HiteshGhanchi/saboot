"""usage: fast_asr.py <maya|srota> <base_url> [clip list]   Same clips through llama.cpp, one at a time: accuracy and real speed."""
import sys, json, base64, time, re, urllib.request, statistics as st
sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
name, base = sys.argv[1:3]; tag = sys.argv[3] if len(sys.argv) > 3 else ""
C = json.load(open(f"out/{tag or 'clips/manifest'}.json", encoding="utf-8"))
def hear(f):
    msg = ([{"role": "system", "content": "style: mixed"}] if name == "maya" else [{"role": "system", "content": ""}]) + [{"role": "user", "content": [{"type": "input_audio", "input_audio": {"data": base64.b64encode(open(f, "rb").read()).decode(), "format": "wav"}}]}]
    if name == "maya": msg.append({"role": "assistant", "content": "language Hindi<asr_text>"})
    b = {"messages": msg, "temperature": 0, "max_tokens": 200, "cache_prompt": False}
    t = time.perf_counter(); r = json.load(urllib.request.urlopen(urllib.request.Request(base+"/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=60))
    x = r["choices"][0]["message"]["content"] or ""; return re.sub(r"^.*<asr_text>", "", x, flags=re.S).strip(), round((time.perf_counter()-t)*1000), r.get("timings", {})
hear(C[0]["file"]); R = []
for c in C: h, ms, g = hear(c["file"]); R.append(dict(n=c["n"], sec=c["sec"], ms=ms, hyp=h))
out = f"{name}-fast" + (f"_{tag}" if tag else ""); json.dump(R, open(f"out/asr_{out}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if tag: json.dump({str(r["n"]): r["hyp"] for r in R}, open(f"out/text_{out}.json", "w", encoding="utf-8"), ensure_ascii=False)
x = sorted(r["ms"] for r in R); print(out, len(R), "clips | ms per clip: median", int(st.median(x)), "p95", x[int(.95*(len(x)-1))], "max", x[-1]); print([r["hyp"] for r in R[:3]])
