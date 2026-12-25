"""Short replies to a read-back such as 'पौने दो सौ, यानी एक सौ पचहत्तर रुपये. सही है?'  Speaks them, builds out/clips_confirm.json."""
import os, io, json, sys, time, urllib.request, urllib.error, numpy as np, soundfile as sf, librosa
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode = True
# text, right verdict, corrected amount if the customer gives one
R = [("हाँ।","yes",None),("जी।","yes",None),("हाँ जी।","yes",None),("हाँ, सही है।","yes",None),("हाँ हाँ।","yes",None),("जी हाँ, बिल्कुल।","yes",None),("सही है।","yes",None),("ठीक है।","yes",None),("yes, correct.","yes",None),("हाँ, यही है।","yes",None),
 ("नहीं।","no",None),("जी नहीं।","no",None),("ना।","no",None),("नहीं नहीं।","no",None),("गलत है।","no",None),("नहीं, यह गलत है।","no",None),("no, wrong.","no",None),
 ("नहीं, ढाई सौ।","no",250),("नहीं, दो सौ।","no",200),("नहीं, पौने दो सौ।","no",175),("पचपन नहीं, पैंसठ।","no",65),("नहीं, साढ़े तीन हज़ार।","no",3500),("ढाई सौ।","no",250),("नहीं, चौदह सौ निन्यानवे।","no",1499),
 ("क्या?","unclear",None),("हम्म।","unclear",None),("दोबारा बोलिए।","unclear",None),("एक मिनट।","unclear",None),("शायद।","unclear",None),("हाँ, लेकिन कब आएगा?","unclear",None)]
if __name__ == "__main__":
    os.makedirs("out/confirm", exist_ok=True)
    def go(j):
        k, v = j; f = f"out/confirm/{k:02}_{v}.wav"
        if os.path.exists(f): return
        b = json.dumps(dict(text=R[k][0], voice_id="aai-"+v, language="hindi", container="wav", sample_rate=24000, stream=False)).encode()
        for a in range(6):
            try: x, sr = sf.read(io.BytesIO(urllib.request.urlopen(urllib.request.Request("https://tts.us.assemblyai.com/v1/speech", b, {"Authorization": os.environ["ASSEMBLYAI_API_KEY"], "Content-Type": "application/json"}), timeout=40).read()), dtype="float32"); break
            except urllib.error.HTTPError as e:
                if e.code != 429: raise
                time.sleep(4*(a+1))
        x = librosa.effects.trim(librosa.resample(x, orig_sr=sr, target_sr=16000), top_db=40)[0]; sf.write(f, x, 16000)
    J = [(k, v) for k in range(len(R)) for v in ("shubham", "dua")]
    with ThreadPoolExecutor(4) as e: list(e.map(go, J))
    M = [dict(n=n, set="confirm", id=str(k), voice=v, file=os.path.abspath(f"out/confirm/{k:02}_{v}.wav"), sec=round(sf.info(f"out/confirm/{k:02}_{v}.wav").duration, 2), text=R[k][0]) for n, (k, v) in enumerate(J)]
    json.dump(M, open("out/clips_confirm.json", "w", encoding="utf-8"), ensure_ascii=False); print(len(M), "clips", round(sum(m["sec"] for m in M)), "s")
