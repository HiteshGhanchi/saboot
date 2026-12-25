"""Download test models and recordings from Hugging Face. Most useful first, resumable, hash-checked.
Only data files (weights, audio, config). Repo code is not run."""
import json, sys, os, hashlib, urllib.request, urllib.parse, time, threading, re
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.abspath(__file__))
W = [  # kind, repo, local folder, filename pattern
 ("datasets","HumynLabs/e-commerce-customersupport-hinglish-audio","data/ecom",r"\.wav$"),
 ("datasets","addyo07/noisy-hinglish-asr","data/golden",r"golden/v1/splits/hinglish_(clean|noisy)\.parquet$"),
 ("datasets","alpha-ai/Hinglish-TTS-Bench","data/ttsbench",r"\.jsonl$"),
 ("models","pipecat-ai/smart-turn-v3","models/smart-turn",r"v3\.2-cpu\.onnx$"),
 ("models","onnx-community/Kokoro-82M-v1.0-ONNX","models/kokoro",r"(onnx/model\.onnx|voices/h[fm]_.*\.bin|tokenizer\.json|config\.json)$"),
 ("models","sulabhkatiyar/indic-tiny-tts-hindi","models/tiny-tts",r"\.(onnx|json|py|txt|gz|safetensors|tsv|toml)$"),
 ("models","maya-research/maya-transcribe","models/maya",r"\.(safetensors|json|txt|jinja)$"),
 ("models","moorlee/qwen3-asr-0.6b-hinglish","models/srota",r"\.(safetensors|json|txt|jinja)$"),
 ("models","nvidia/nemotron-3.5-asr-streaming-0.6b","models/nemotron",r"\.(safetensors|json|txt|jinja|model)$"),
 ("models","unsloth/Qwen3.5-4B-GGUF","models/llm",r"^Qwen3\.5-4B-Q4_K_M\.gguf$"),
 ("models","unsloth/Qwen3.5-2B-GGUF","models/llm-small",r"^Qwen3\.5-2B-Q4_K_M\.gguf$"),
 ("models","mradermacher/svara-tts-v1-GGUF","models/svara",r"Q4_K_M\.gguf$"),
]
def opener(u, h={}): return urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60)
ORDER=["models/llm-small","models/maya","models/srota","models/nemotron","models/llm","models/svara"]
jobs=[]
for rank,(k,r,d,p) in enumerate(W):
    j=json.load(opener(f"https://huggingface.co/api/{k}/{r}?blobs=true"))
    for s in j["siblings"]:
        f=s["rfilename"]
        if re.search(p,f) and "predictions" not in f:
            pre="datasets/" if k=="datasets" else ""
            jobs.append((ORDER.index(d) if d in ORDER else -1, s.get("size") or 0,f"https://huggingface.co/{pre}{r}/resolve/{j['sha']}/{urllib.parse.quote(f)}",os.path.join(ROOT,d,*re.sub(r'[<>:"|?*]','_',f).split("/")),(s.get("lfs") or {}).get("sha256")))
jobs.sort(); total=sum(j[1] for j in jobs); print(f"{len(jobs)} files, {total/1e9:.1f} GB",flush=True)
def go(j):
    _,size,u,p,sha=j; os.makedirs(os.path.dirname(p),exist_ok=True)
    if os.path.exists(p) and os.path.getsize(p)==size: return
    for a in range(6):
        try:
            t=p+".part"; have=os.path.getsize(t) if os.path.exists(t) else 0
            if have<size or size==0:
                with opener(u,{"Range":f"bytes={have}-"} if have else {}) as r, open(t,"ab" if have and r.status==206 else "wb") as o:
                    while b:=r.read(1<<20): o.write(b)
            if sha:
                h=hashlib.sha256()
                with open(t,"rb") as x:
                    while b:=x.read(1<<22): h.update(b)
                if h.hexdigest()!=sha: os.remove(t); raise IOError("hash mismatch")
            os.replace(t,p)
            if size>5e6: print(time.strftime("%H:%M:%S"),"ok",os.path.relpath(p,ROOT),f"{size/1e6:.0f}MB",flush=True)
            return
        except Exception as e: err=e; time.sleep(2)
    print("FAILED",p,err,flush=True)
with ThreadPoolExecutor(3) as e: list(e.map(go,jobs))
print("DONE",flush=True)
