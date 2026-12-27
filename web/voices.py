"""Records the story's lines and finds when each word is spoken, for the captions: python web/voices.py OUT_FOLDER"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
sys.path[:0] = [".", "web"]; sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from saboot.agent.mind_keys import secret
from story import LINES

OUT, H = Path(sys.argv[1]), httpx.Client(timeout=90)


def make(item):
    name, ((voice, language), text) = item; f, words = OUT / f"{name}.wav", OUT / f"{name}.json"
    if f.exists() and words.exists() and json.loads(words.read_text(encoding="utf-8"))["text"] == text: return name
    r = H.post("https://tts.us.assemblyai.com/v1/speech", headers={"Authorization": secret("ASSEMBLYAI_API_KEY")}, json=dict(text=text, voice_id=voice, language=language, container="wav", sample_rate=48000, stream=False)); r.raise_for_status(); f.write_bytes(r.content)
    r = H.post(f"https://api.deepgram.com/v1/listen?model=nova-3&language={'en' if language == 'english' else 'hi'}&punctuate=true", content=r.content, headers={"Authorization": "Token " + secret("DEEPGRAM_API_KEY"), "Content-Type": "audio/wav"}); r.raise_for_status()
    a = r.json(); heard = a["results"]["channels"][0]["alternatives"][0]
    words.write_text(json.dumps(dict(text=text, seconds=a["metadata"]["duration"], heard=heard["transcript"], words=[(w["word"], w["start"], w["end"]) for w in heard["words"]]), ensure_ascii=False), encoding="utf-8"); return name


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool: names = list(pool.map(make, LINES.items()))
    for n in names: d = json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")); print(n, round(d["seconds"], 1), d["heard"])
