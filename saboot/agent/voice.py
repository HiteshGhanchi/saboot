"""Hearing and speaking. Maya (open, on our GPU) listens, Deepgram is the second listener and the fallback.

Shubham from AssemblyAI speaks. Without a key, or when it does not answer in time, the open Indic Tiny TTS speaks instead."""
import asyncio
import base64
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import wave
from collections import OrderedDict
from concurrent.futures import Future
from pathlib import Path

import httpx
import numpy as np

from .mind_keys import secret

ROOT = Path(__file__).resolve().parents[2]
MODELS = Path(os.environ.get("SABOOT_MODELS", ROOT / "spikes/models"))
LLAMA = Path(os.environ.get("SABOOT_LLAMA", ROOT / "spikes/tools/llama/llama-server.exe"))
RATE = 16000
THREADS = int(os.environ.get("SABOOT_THREADS", 6))  # more threads than processors made the voice ten times slower in a small container


def wav(pcm16, rate=RATE):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm16)
    return b.getvalue()


class Speaker:
    def __init__(self):
        sys.path.insert(0, str(MODELS / "tiny-tts"))
        from indic_tiny_tts.export.onnx_infer import TinyTTSOnnx
        self.t = TinyTTSOnnx.from_pretrained(str(MODELS / "tiny-tts"), threads=THREADS)
        self.made, self.lock = OrderedDict(), threading.Lock()
        key = secret("ASSEMBLYAI_API_KEY") if os.environ.get("SABOOT_SPEAKER", "shubham") == "shubham" else None
        self.http = httpx.Client(timeout=4.0, headers={"Authorization": key}) if key else None
        self.rest = 0.0  # after a failure the open voice speaks for a minute, so callers do not wait again and again
        self._tiny("एक सेकंड।")
        self.say("एक सेकंड।")

    def say(self, text):
        """The last 256 lines are kept. A line that is already being made is waited for, not made a second time."""
        with self.lock:
            f, mine = self.made.get(text), text not in self.made
            if mine:
                f = self.made[text] = Future()
                if len(self.made) > 256:
                    self.made.popitem(last=False)
            else:
                self.made.move_to_end(text)
        if mine:
            try:
                f.set_result(self._say(text))
            except Exception as e:
                with self.lock:
                    self.made.pop(text, None)
                f.set_exception(e)
        return f.result()

    def _say(self, text):
        if self.http and time.monotonic() > self.rest:
            try:
                r = self.http.post("https://tts.us.assemblyai.com/v1/speech", json=dict(text=text, voice_id="aai-shubham", language="hindi", container="wav", sample_rate=24000, stream=False))
                r.raise_for_status()
                with wave.open(io.BytesIO(r.content)) as w:
                    if w.getnframes():
                        return r.content
            except (httpx.HTTPError, wave.Error, EOFError):
                pass
            self.rest = time.monotonic() + 60
        return self._tiny(text)

    def _tiny(self, text):
        a = np.asarray(self.t.synthesize(text, voice="male"), np.float32)
        return wav((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes(), self.t.sample_rate)


class TurnEnd:
    """Has the customer finished? Loudness finds pauses, Smart Turn judges them, and a timer is the backup."""
    FRAME = 512

    def __init__(self):
        import onnxruntime as ort
        from transformers import WhisperFeatureExtractor
        self.fe = WhisperFeatureExtractor(chunk_length=8)
        so = ort.SessionOptions(); so.intra_op_num_threads = min(2, THREADS)
        self.s = ort.InferenceSession(str(next((MODELS / "smart-turn").rglob("*.onnx"))), so, providers=["CPUExecutionProvider"])

    def finished(self, pcm):
        a = np.frombuffer(pcm, "<i2").astype(np.float32)[-128000:] / 32768
        a = np.pad(a, (128000 - len(a), 0))
        f = self.fe(a, sampling_rate=RATE, return_tensors="np", padding="max_length", max_length=128000, truncation=True, do_normalize=True).input_features.astype(np.float32)
        return float(self.s.run(None, {self.s.get_inputs()[0].name: f})[0].reshape(-1)[0]) > 0.5


class Segmenter:
    """Feeds on 32 ms frames. Returns events: 'speech' once the customer is clearly talking, or the finished audio."""

    def __init__(self, judge=None):
        self.judge, self.floor = judge, 0.004
        self.reset()

    def reset(self):
        self.buf, self.pre, self.loud, self.quiet, self.talking, self.asked = bytearray(), [], 0, 0, False, False

    def feed(self, frame):
        x = np.frombuffer(frame, "<i2").astype(np.float32) / 32768
        e = float(np.sqrt(np.mean(x * x)))
        loud = e > max(0.010, 3.0 * self.floor)
        if not loud and not self.talking:
            self.floor = 0.97 * self.floor + 0.03 * e
        if not self.talking:
            self.pre = [*self.pre[-12:], frame]
            self.loud = self.loud + 1 if loud else max(0, self.loud - 1)
            if self.loud >= 3:  # about 100 ms, short enough for a quick "haan"
                self.talking, self.buf, self.quiet = True, bytearray(b"".join(self.pre)), 0
                return "speech"
            return None
        self.buf += frame
        self.quiet = 0 if loud else self.quiet + 1
        if loud:
            self.asked = False
        done = self.quiet >= 38 or len(self.buf) > RATE * 2 * 25  # 1.2 s of silence, or 25 s of talking
        if not done and self.quiet >= 11 and not self.asked:  # about 350 ms
            self.asked = True
            done = self.judge(bytes(self.buf)) if self.judge else False
        if done:
            out = bytes(self.buf); self.reset()
            return out
        return None


def gpu():
    """The separate graphics card, when a laptop also has a slower built-in one."""
    if os.environ.get("SABOOT_GPU"):
        return ["-dev", os.environ["SABOOT_GPU"]]
    try:
        out = subprocess.run([str(LLAMA), "--list-devices"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    found = re.findall(r"^\s*(\w+):.*(?:NVIDIA|Radeon RX)", out.stdout + out.stderr, re.M)
    return ["-dev", found[0]] if found else []


class Ears:
    def __init__(self, port=8092):
        self.url, self.proc = os.environ.get("SABOOT_MAYA_URL", f"http://127.0.0.1:{port}"), None
        self.http = httpx.Client(timeout=5.0)
        self.cloud = os.environ.get("SABOOT_LISTENER", "maya") == "deepgram"  # for servers without a graphics card
        if self.cloud:
            return
        if "SABOOT_MAYA_URL" not in os.environ and LLAMA.exists():
            self.proc = subprocess.Popen([str(LLAMA), "-m", str(MODELS / "llm/maya-f16.gguf"), "--mmproj", str(MODELS / "llm/mmproj-maya.gguf"), "-ngl", "99", *gpu(),
                                          "-c", "2048", "-np", "1", "--host", "127.0.0.1", "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ready(self):
        if self.cloud:
            return bool(secret("DEEPGRAM_API_KEY"))
        try:
            return self.http.get(self.url + "/health").status_code == 200
        except httpx.HTTPError:
            return False

    def close(self):
        if self.proc:
            self.proc.terminate()

    def maya(self, pcm, timeout=1.5):
        body = {"temperature": 0, "max_tokens": 200, "cache_prompt": False, "messages": [
            {"role": "system", "content": "style: mixed"},
            {"role": "user", "content": [{"type": "input_audio", "input_audio": {"data": base64.b64encode(wav(pcm)).decode(), "format": "wav"}}]},
            {"role": "assistant", "content": "language Hindi<asr_text>"}]}
        r = self.http.post(self.url + "/v1/chat/completions", json=body, timeout=timeout)
        r.raise_for_status()
        return re.sub(r"^.*<asr_text>", "", r.json()["choices"][0]["message"]["content"] or "", flags=re.S).strip()

    async def deepgram(self, pcm, timeout=4.0):
        """None means it could not be reached. '' means it heard nothing."""
        import websockets
        key = secret("DEEPGRAM_API_KEY")
        if not key:
            return None
        url = "wss://api.deepgram.com/v2/listen?model=flux-general-multi-v1.5&language_hint=hi&language_hint=en&encoding=linear16&sample_rate=16000"

        async def run():
            got = ""
            async with websockets.connect(url, additional_headers={"Authorization": f"Token {key}"}) as ws:
                data = pcm + b"\0" * RATE * 2
                for i in range(0, len(data), 2560):
                    await ws.send(data[i:i + 2560])
                await ws.send(json.dumps({"type": "CloseStream"}))
                async for m in ws:
                    m = json.loads(m)
                    if m.get("type") == "TurnInfo" and (m.get("transcript") or "").strip():
                        got = m["transcript"]
                        if m.get("event") == "EndOfTurn":
                            break
            return got.strip()
        try:
            return await asyncio.wait_for(run(), timeout)
        except Exception:
            return None

    def second(self, pcm, language="hi"):
        """The second listener for one-word replies: Deepgram one-shot, 0.33 s. None if it cannot be reached, which never counts as a yes."""
        key = secret("DEEPGRAM_API_KEY")
        if not key:
            return None
        try:
            r = self.http.post(f"https://api.deepgram.com/v1/listen?model=nova-3&language={language}", content=wav(pcm), headers={"Authorization": f"Token {key}", "Content-Type": "audio/wav"}, timeout=2.5)
            r.raise_for_status()
            return r.json()["results"]["channels"][0]["alternatives"][0]["transcript"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError):
            return None

    def check(self, pcm):
        """The listener that must also hear a yes. Without Maya it is Deepgram's mixed-language mode, which is less independent."""
        return self.second(pcm, "multi" if self.cloud else "hi")

    async def hear(self, pcm):
        """→ (text, which listener)"""
        if self.cloud:
            return await asyncio.to_thread(self.second, pcm, "hi"), "Deepgram"
        try:
            return await asyncio.to_thread(self.maya, pcm), "Maya"
        except (httpx.HTTPError, KeyError, ValueError):
            return await self.deepgram(pcm), "Deepgram"
