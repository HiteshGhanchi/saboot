"""Phone calls in both companies' formats and from Asterisk. The sound path is real; the voice models are replaced."""
import asyncio
import base64
import io
import json
import socket
import struct
import sys
import time
import types
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from test_api import A, Fake, JPG, SAID
from saboot.api import phone

KEY = "k" * 20
LOUD, QUIET = np.full(1600, 9000, "<i2").tobytes(), bytes(3200)


def spoken(text, seconds=.2, rate=24000):
    f = io.BytesIO()
    with wave.open(f, "wb") as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(rate); o.writeframes(np.full(int(rate * seconds), 3000, "<i2").tobytes())
    return f.getvalue()


class Seg:
    """Loud frames are speech, a quiet frame ends it."""
    def __init__(self, finished): self.got = b""
    def feed(self, f):
        loud = np.abs(np.frombuffer(f, "<i2")).mean() > 1000
        if loud: first = not self.got; self.got += f; return "speech" if first else None
        if self.got: r, self.got = self.got, b""; return r


class Ears:
    said, second = [], "same"
    cloud = True
    async def hear(self, pcm): Ears.last = self.said.pop(0); return Ears.last, "fake"
    def check(self, pcm): return self.last if self.second == "same" else self.second
    def close(self): pass


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(A, "mind", Fake()); A.demo.reset(); SAID.clear(); Ears.said, Ears.second = [], "same"
    monkeypatch.setenv("SABOOT_PHONE_KEY", KEY)
    monkeypatch.setitem(sys.modules, "saboot.agent.voice", types.SimpleNamespace(Segmenter=Seg))
    monkeypatch.setitem(A.voice, "on", True); monkeypatch.setitem(A.voice, "ears", Ears()); monkeypatch.setitem(A.voice, "judge", types.SimpleNamespace(finished=None))
    monkeypatch.setitem(A.voice, "speaker", types.SimpleNamespace(say=spoken))
    SAID.update({"मेरा केटल टूटा है": dict(intent="new_problem", problem="damaged", wants="refund"), "पैसे वापस": dict(wants="refund"), "हाँ भेज दो": dict(consent="yes"), "हाँ शायद": dict(consent="unclear"),
                 "मेरे पास फ़ोटो नहीं है": {}, "हाँ उठा लो": dict(consent="yes"), "बैग कहाँ है": dict(intent="new_problem", problem="late")})
    with TestClient(A.app) as c: yield c


class Caller:
    """The phone company's side of the line."""
    def __init__(self, ws, twilio, number="+910000000101"):
        self.ws, self.tw = ws, twilio; sid = "streamSid" if twilio else "stream_sid"
        ws.send_json(dict(event="connected")); ws.send_json({"event": "start", sid: "S1", "start": {"from": number, "media_format": {"sample_rate": "8000"}}})
        self.sid, self.heard, self.bytes = sid, [], 0

    def until(self, phrase, echo=True):
        """Plays what arrives and answers its marks until this phrase has been said."""
        while True:
            m = self.ws.receive_json(); assert m[self.sid] == "S1"
            if m["event"] == "media":
                n = len(base64.b64decode(m["media"]["payload"])); self.bytes += n; assert n % (160 if self.tw else 320) == 0
            if m["event"] == "mark":
                if echo: self.ws.send_json(m)
                id_ = int(m["mark"]["name"])
                p = A.demo.db.one("SELECT phrase FROM utterances WHERE id=?", id_)["phrase"] if id_ > 0 else "free"
                self.heard.append(p)
                if p == phrase: return self.heard

    def send(self, pcm): self.ws.send_json({"event": "media", self.sid: "S1", "media": {"payload": base64.b64encode(phone.to_ulaw(pcm) if self.tw else pcm).decode()}})
    def say(self, text): Ears.said.append(text); self.send(LOUD); self.send(QUIET)
    def key(self, d): self.ws.send_json({"event": "dtmf", self.sid: "S1", "dtmf": {"digit": d}})


def actions(): return A.demo.db.all("SELECT kind,state FROM actions")
def ring(w): return w.websocket_connect(f"/phone/{KEY}")


@pytest.mark.parametrize("twilio", [False, True])
def test_a_refund_by_phone(w, twilio):
    with ring(w) as ws:
        c = Caller(ws, twilio); c.until("free"); c.say("मेरा केटल टूटा है"); assert "FACT.order" in c.until("ASK.photo")
        case = A.demo.db.one("SELECT * FROM cases"); t = json.loads(case["data"])["token"] if isinstance(case["data"], str) else case["data"]["token"]
        w.post("/api/signin", json=dict(customer="C-101")); assert [o["id"] for o in w.get("/api/orders").json()["orders"] if o["on_phone"]] == ["SB-10482"]
        assert w.post(f"/api/cases/{case['id']}/photo", content=JPG, headers={"X-Case-Token": t}).status_code == 200; c.until("OPTIONS")
        c.say("पैसे वापस"); c.until("CONSENT.refund"); assert not actions(); time.sleep(.1)
        c.say("हाँ भेज दो"); c.until("PROMISE.refund"); assert actions() == [dict(kind="refund", state="pending")] and c.bytes


def consent(w, c):
    c.until("free"); c.say("मेरा केटल टूटा है"); c.until("ASK.photo"); c.say("मेरे पास फ़ोटो नहीं है"); c.until("CONSENT.pickup", echo=False)


def test_no_photo_leads_to_a_pickup_and_keys_can_answer(w):
    with ring(w) as ws:
        c = Caller(ws, True); c.until("free"); c.say("मेरा केटल टूटा है"); c.until("ASK.photo"); c.say("मेरे पास फ़ोटो नहीं है"); c.until("CONSENT.pickup"); time.sleep(.1)
        c.key("1"); c.until("ASK.buttons"); assert not actions(); time.sleep(.1)  # the keys were not explained yet
        c.key("1"); c.until("ACTION.pickup")
        assert [a["kind"] for a in actions()] == ["pickup"]


def test_the_first_repeat_already_offers_the_key(w):
    with ring(w) as ws:
        c = Caller(ws, True); c.until("free"); c.say("मेरा केटल टूटा है"); c.until("ASK.photo"); c.say("मेरे पास फ़ोटो नहीं है"); c.until("CONSENT.pickup"); time.sleep(.1)
        c.say("हाँ शायद"); assert "ASK.unclear" in c.until("CONSENT.pickup"); assert not actions(); time.sleep(.1)
        c.key("1"); c.until("ACTION.pickup"); assert [a["kind"] for a in actions()] == ["pickup"]


def test_key_two_after_the_repeat_is_a_no(w):
    with ring(w) as ws:
        c = Caller(ws, True); c.until("free"); c.say("मेरा केटल टूटा है"); c.until("ASK.photo"); c.say("मेरे पास फ़ोटो नहीं है"); c.until("CONSENT.pickup"); time.sleep(.1)
        c.say("हाँ शायद"); c.until("CONSENT.pickup"); time.sleep(.1); c.key("2"); c.until("ASK.change"); assert not actions()


def test_a_yes_over_a_question_that_was_not_heard_does_nothing(w):
    with ring(w) as ws:
        c = Caller(ws, True); consent(w, c); c.key("1"); c.until("CONSENT.pickup"); assert not actions()


def test_marks_returned_after_an_interruption_do_not_count(w):
    """Twilio returns the marks of what was cut off, as if it had been played."""
    with ring(w) as ws:
        c = Caller(ws, True); consent(w, c); id_ = A.demo.db.one("SELECT id FROM utterances WHERE phrase='CONSENT.pickup'")["id"]
        c.say("हाँ उठा लो"); c.ws.send_json(dict(event="mark", streamSid="S1", mark=dict(name=str(id_)))); c.until("CONSENT.pickup")
        assert not actions() and not A.demo.db.one("SELECT heard FROM utterances WHERE id=?", id_)["heard"]


def test_order_by_keypad_and_unknown_order(w):
    with ring(w) as ws:
        c = Caller(ws, False); c.until("free"); [c.key(d) for d in "477"]; assert "FACT.order" in c.until("ASK.topic")
    with ring(w) as ws:
        c = Caller(ws, False); c.until("free")
        for _ in range(3): c.say("कुछ और"); c.until("free")
        with pytest.raises(WebSocketDisconnect):
            while True: ws.receive_json()


def test_the_door_is_closed_without_the_key(w, monkeypatch):
    assert w.get("/phone/wrong").status_code == 404 and w.get(f"/phone/{KEY}").json() == dict(url=f"wss://testserver/phone/{KEY}")
    r = w.post(f"/phone/{KEY}"); assert "<Connect><Stream" in r.text and r.headers["content-type"].startswith("text/xml")
    monkeypatch.setenv("SABOOT_PHONE_KEY", ""); assert w.get("/phone/x").status_code == 404
    with pytest.raises(WebSocketDisconnect):
        with ring(w) as ws: ws.receive_json()


@pytest.mark.parametrize("text,order", [("मेरा केटल", "SB-10482"), ("10482", "SB-10482"), ("चार आठ दो", "SB-10482"), ("बैग नहीं आया", "SB-10477"), ("केटल और बैग", None), ("नमस्ते", None), ("82", None)])
def test_finding_the_order(w, text, order):
    o = phone.find_order(text, A.demo.db.all("SELECT * FROM orders")); assert (o and o["id"]) == order


def test_sound_conversion():
    x = (np.sin(np.arange(8000) * 2 * np.pi * 440 / 8000) * 12000).astype("<i2")
    y = np.frombuffer(phone.from_ulaw(phone.to_ulaw(x.tobytes())), "<i2"); assert np.abs(y.astype(int) - x).max() < 500
    assert phone.to_ulaw(bytes(4)) == b"\xff\xff" and phone.from_ulaw(b"\x00\x80\xff") == struct.pack("<3h", -32124, 32124, 0)
    d = phone.Double(); up = b"".join(d.feed(x[i:i + 160].tobytes()) for i in range(0, 8000, 160)); z = np.frombuffer(up, "<i2")
    want = np.sin((np.arange(16000) - 23) * 2 * np.pi * 440 / 16000) * 12000; assert len(z) == 16000 and np.abs(z[100:] - want[100:]).max() < 200
    assert len(phone.for_phone(spoken("", 1), 8000)) == 16000


def test_a_call_from_asterisk(monkeypatch, w):
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    monkeypatch.setenv("SABOOT_EXCHANGE", str(port)); frame = lambda k, b: struct.pack(">BH", k, len(b)) + b

    async def go():
        server = await phone.exchange(); r, o = await asyncio.open_connection("127.0.0.1", port); o.write(frame(1, bytes(16)))

        async def play(seconds):
            n = 0
            try:
                while True:
                    k, size = struct.unpack(">BH", await asyncio.wait_for(r.readexactly(3), seconds)); b = await r.readexactly(size); assert k == 0x10 and size <= 320; n += size
            except asyncio.TimeoutError: return n
        assert await play(.6); o.write(frame(3, b"4") + frame(3, b"8") + frame(3, b"2")); assert await play(.8)
        assert A.demo.db.one("SELECT order_id FROM cases")["order_id"] == "SB-10482" and A.demo.live
        o.write(frame(0, b"")); await asyncio.sleep(.3); assert not A.demo.live; server.close()
    asyncio.run(go())


def test_on_a_public_server_every_caller_has_a_private_shop(w, monkeypatch):
    monkeypatch.setattr(A, "PUBLIC", True); monkeypatch.setattr(A.demo, "all", type(A.demo.all)())
    with ring(w) as ws:
        ws.send_json(dict(event="start", streamSid="S1", start=dict(customParameters={"from": "0000000101"})))
        for d in "482": ws.send_json(dict(event="dtmf", streamSid="S1", dtmf=dict(digit=d)))
        while ws.receive_json()["event"] != "clear": pass
        time.sleep(.5); shop = list(A.demo.all.values())[-1][0]
        assert len(A.demo.all) == 1 and shop.db.one("SELECT order_id FROM cases")["order_id"] == "SB-10482" and not A.demo.first.db.all("SELECT * FROM cases")
