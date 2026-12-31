"""The hosted voice speaks first. When it fails, the open voice on our own processor must speak, so a caller never hears silence."""
import io
import threading
import wave
from collections import OrderedDict

import httpx
import numpy as np
import pytest

from saboot.agent.voice import Speaker, wav


class Tiny:
    sample_rate = 24000
    def __init__(self): self.said = []
    def synthesize(self, text, voice): self.said.append((text, voice)); return np.zeros(2400, "f4")


def speaker(answer):
    s = Speaker.__new__(Speaker)  # without loading the model files
    s.t, s.made, s.lock, s.rest, s.asked = Tiny(), OrderedDict(), threading.Lock(), 0.0, []
    def reply(request): s.asked.append(request); return answer(request)
    s.http = httpx.Client(transport=httpx.MockTransport(reply))
    return s


def sound(n=4800): return wav(b"\1\0" * n, 24000)
def late(request): raise httpx.ReadTimeout("too slow")


def test_the_hosted_voice_speaks_and_a_line_is_made_once():
    s = speaker(lambda r: httpx.Response(200, content=sound()))
    assert s.say("नमस्ते") == sound() == s.say("नमस्ते") and len(s.asked) == 1 and not s.t.said


@pytest.mark.parametrize("answer", [late, lambda r: httpx.Response(402), lambda r: httpx.Response(200, content=b"not a sound"), lambda r: httpx.Response(200, content=sound(0))])
def test_when_it_fails_the_open_voice_speaks_and_the_next_caller_does_not_wait(answer):
    s = speaker(answer)
    for line in ("एक", "दो"):
        with wave.open(io.BytesIO(s.say(line))) as w: assert w.getnframes() == 2400
    assert len(s.asked) == 1 and s.t.said == [("एक", "male"), ("दो", "male")]


def test_the_hosted_voice_is_tried_again_after_the_rest():
    s = speaker(late); s.say("एक"); s.rest = 0.0; s.say("दो")
    assert len(s.asked) == 2


def test_without_a_key_only_the_open_voice_speaks():
    s = speaker(late); s.http = None; s.say("एक")
    assert not s.asked and s.t.said
