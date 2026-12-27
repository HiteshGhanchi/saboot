"""Records the story's lines and checks them with speech recognition.

spikes/.venv/Scripts/python web/voices.py OUT_FOLDER     needs numpy and soundfile

The narrator is an Indian voice from AssemblyAI, speaking English."""
import io, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, soundfile as sf
sys.path[:0] = [".", "web"]; sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from saboot.agent.mind_keys import secret
from story import LINES

OUT, RATE = Path(sys.argv[1]), 48000


def post(url, body, **headers): return urllib.request.urlopen(urllib.request.Request(url, body, {k.replace("_", "-"): v for k, v in headers.items()}, method="POST"), timeout=90).read()


def narrator(text):
    text = text.replace("Saboot", "सबूत").replace("AGI", "A G I").replace("24 December", "the twenty fourth of December").replace("3 January", "the third of January")  # the Hindi name, and no Hindi numbers
    r = post("https://tts.us.assemblyai.com/v1/speech", json.dumps(dict(text=text, voice_id="aai-shubham", language="hindi", container="wav", sample_rate=RATE, stream=False)).encode(), Authorization=secret("ASSEMBLYAI_API_KEY"), Content_Type="application/json")
    return sf.read(io.BytesIO(r), dtype="float32")[0]


def make(item):
    name, text = item; f, words, plain = OUT / f"{name}.wav", OUT / f"{name}.json", " ".join(text.replace("|", " ").split())
    if f.exists() and words.exists() and json.loads(words.read_text(encoding="utf-8"))["text"] == plain: return
    x = narrator(plain); loud = np.flatnonzero(np.abs(x) > .01); x = x[max(0, loud[0] - RATE // 20):loud[-1] + RATE // 8]; sf.write(f, x, RATE)
    r = post("https://api.deepgram.com/v1/listen?model=nova-3&language=multi&punctuate=true", f.read_bytes(), Authorization="Token " + secret("DEEPGRAM_API_KEY"), Content_Type="audio/wav")
    heard = json.loads(r)["results"]["channels"][0]["alternatives"][0]
    words.write_text(json.dumps(dict(text=plain, seconds=len(x) / RATE, heard=heard["transcript"], words=[(w["word"], w["start"], w["end"]) for w in heard["words"]]), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool: list(pool.map(make, LINES.items()))
    all_ = {n: json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")) for n in LINES}
    for n, d in all_.items(): print(n, round(d["seconds"], 1), d["heard"])
    print(round(sum(d["seconds"] for d in all_.values())), "seconds of talking")
