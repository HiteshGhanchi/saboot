"""The server, over real HTTP and WebSocket calls. The model is replaced by hand-written answers."""
import os

os.environ.update(SABOOT_TEST="1", SABOOT_VOICE="0")
os.environ.pop("SABOOT_CONSOLE_KEY", None)
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import saboot.api.app as A
from saboot.agent import photo as photos
from saboot.sim.seed import owner
from test_calls import BASE

SAID, JPG = {}, photos.sample()


class Fake:
    order = A.mind.order
    def ask(self, line, text, topics=None): return ({**BASE, **SAID[text]}, "fake", 1, []) if text in SAID else (None, "none", 1, ["both down"])


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(A, "mind", Fake()); A.demo.reset(); SAID.clear()
    SAID.update({"टूटा है": dict(intent="new_problem", problem="damaged"), "पैसे वापस": dict(wants="refund"), "हाँ भेज दो": dict(consent="yes")})
    with TestClient(A.app) as c: yield c


def begin(w, order="SB-10482"):
    assert w.post("/api/signin", json=dict(customer=owner(order))).status_code == 200; r = w.post("/api/calls", json=dict(order_id=order)).json(); return r["case_id"], r["token"]


def until(ws, kind="receipt"):
    out = []
    while True:
        m = ws.receive_json(); out.append(m)
        if m["type"] == "say": ws.send_json(dict(type="played", id=m["id"]))
        if m["type"] == kind: return out


def test_full_refund_over_the_wire(w):
    id_, t = begin(w); h = {"X-Case-Token": t}
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="टूटा है")); assert until(ws)[-1]["receipt"]["stage"] == "photo"
        assert w.post(f"/api/cases/{id_}/photo", content=JPG, headers=h).status_code == 200; assert until(ws)[-1]["receipt"]["stage"] == "options"
        ws.send_json(dict(type="text", text="पैसे वापस")); until(ws)
        ws.send_json(dict(type="text", text="हाँ भेज दो")); r = until(ws)[-1]["receipt"]
    assert r["action"]["state"] == "pending" and r["action"]["bank_ref"] is None and r["promises"][0]["due_on"] == "2027-01-14"
    w.post("/api/demo", json=dict(do="event", value="processed")); w.post("/api/demo", json=dict(do="event", value="referenced"))
    assert w.get(f"/api/cases/{id_}", headers=h).json()["action"]["bank_ref"]
    w.post("/api/demo", json=dict(do="day", value="9")); r = w.get(f"/api/cases/{id_}", headers=h).json(); assert r["messages"]
    p = [p for p in r["promises"] if p["state"] == "asked"]; assert p, r["promises"]
    assert w.post(f"/api/cases/{id_}/confirm", json=dict(promise_id=p[0]["id"], arrived=True), headers=h).status_code == 200
    assert w.get(f"/api/cases/{id_}", headers=h).json()["action"]["state"] == "confirmed"


def test_other_customers_are_kept_out(w):
    id_, t = begin(w)
    for call in (lambda h: w.get(f"/api/cases/{id_}", headers=h), lambda h: w.post(f"/api/cases/{id_}/photo", content=b"\xff\xd8\xff", headers=h), lambda h: w.post(f"/api/cases/{id_}/address", json=dict(text="12345678901"), headers=h), lambda h: w.post(f"/api/cases/{id_}/facts/1/dispute", headers=h)):
        assert call({}).status_code == 403 and call({"X-Case-Token": "x"}).status_code == 403
    with pytest.raises(WebSocketDisconnect):
        with w.websocket_connect(f"/ws/{id_}?token=no") as ws: ws.receive_json()


def test_bad_input(w):
    id_, t = begin(w); h = {"X-Case-Token": t}; assert w.post(f"/api/cases/{id_}/photo", content=JPG, headers=h).status_code == 409; A.demo.case(id_).put("photo")
    assert w.post(f"/api/cases/{id_}/photo", content=b"<script>", headers=h).status_code == 400 and w.post(f"/api/cases/{id_}/photo", content=b"\xff\xd8\xff" + b"0" * 6_100_000, headers=h).status_code == 413
    assert w.post("/api/calls", json=dict(order_id="x")).status_code == 404 and w.post("/api/demo", json=dict(do="rm")).status_code == 400
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws)
        for junk in ("not json", "[1]", "3", '{"type":"played","id":"x"}', '{"type":"text","text":5}'): ws.send_text(junk)
        ws.send_bytes(b"\0" * 99999); ws.send_json(dict(type="text", text="टूटा है")); assert until(ws)[-1]


def test_console_key(w, monkeypatch):
    monkeypatch.setenv("SABOOT_CONSOLE_KEY", "s3"); assert w.get("/api/console").status_code == 403 and w.post("/api/demo", json=dict(do="reset")).status_code == 403
    assert w.get("/api/console", headers={"X-Console-Key": "s3"}).status_code == 200


def test_no_model_goes_to_a_person_who_replies(w):
    id_, t = begin(w)
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="कुछ और")); assert until(ws)[-1]["receipt"]["stage"] == "person"
        assert w.post(f"/api/console/{id_}/reply", json=dict(name="Ravi", text="Main dekh raha hoon")).status_code == 200; assert "Ravi" in until(ws)[-1]["receipt"]["messages"][-1]["text"]
    d = w.get(f"/api/console/{id_}").json(); assert len(d["brief"]) == 3 and "कुछ और" in d["brief"][1] and d["facts"][0]["value"] == "₹1,499" and d["promises"][0]["state"] == "kept"


def test_pages_and_address(w):
    assert "proves it." in w.get("/").text and "Your orders" in w.get("/shop").text and w.get("/static/base.css").status_code == 200 and "Support console" in w.get("/console").text
    SAID["पता"] = dict(intent="change_address"); id_, t = begin(w, "SB-10490")
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="पता")); assert until(ws)[-1]["receipt"]["show"] == "address"
    assert w.post(f"/api/cases/{id_}/address", json=dict(text="44, New Road, Nashik"), headers={"X-Case-Token": t}).status_code == 200


def test_lost_gateway_reply_can_be_shown_from_the_console(w):
    id_, t = begin(w); h = {"X-Case-Token": t}; w.post("/api/demo", json=dict(do="gateway", value="timeout_after"))
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="टूटा है")); until(ws); w.post(f"/api/cases/{id_}/photo", content=JPG, headers=h); until(ws)
        for x in ("पैसे वापस", "हाँ भेज दो"): ws.send_json(dict(type="text", text=x)); r = until(ws)[-1]["receipt"]
    assert r["action"]["state"] == "unknown" and w.get("/api/console").json()["gateway"] == "timeout_after"
    w.post("/api/demo", json=dict(do="gateway", value="ok")); w.post("/api/demo", json=dict(do="retry")); assert w.get(f"/api/cases/{id_}", headers=h).json()["action"]["state"] == "pending" and len(A.demo.gw.requests) == 1


def test_silence_is_noticed_and_the_call_ends(w, monkeypatch):
    class Quiet:
        def say(self, text): return b"sound"
        def finished(self, pcm): return True
    monkeypatch.setitem(A.voice, "on", True); monkeypatch.setitem(A.voice, "speaker", Quiet()); monkeypatch.setitem(A.voice, "judge", Quiet()); monkeypatch.setattr(A, "QUIET", .3)
    i, t = begin(w)
    with w.websocket_connect(f"/ws/{i}?token={t}") as ws:
        until(ws); ws.send_bytes(b"\0" * 1024)
        said = [next(m["text"] for m in until(ws) if m["type"] == "say") for _ in range(3)]
        assert "सुन रहे हैं" in said[0] and "बंद कर रहा हूँ" in said[2]
        with pytest.raises(WebSocketDisconnect) as e: ws.receive_json()
        assert e.value.code == 4000
    assert A.demo.case(i).case["stage"] == "open"


def test_console_numbers_and_hidden_otp(w):
    i, t = begin(w)
    with w.websocket_connect(f"/ws/{i}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="मेरा OTP 482913 है")); m = until(ws); assert next(x for x in m if x["type"] == "heard")["text"] == "मेरा OTP [hidden] है"
    n = w.get("/api/console").json()["numbers"]; assert (n["calls"], n["alone"]) == (1, 0) and n["why"] == [["the language model is not available", 1]] and n["actions"] == n["consents"] == 0


def test_a_line_no_listener_could_hear_is_asked_again(w, monkeypatch):
    """Found while filming: both listeners were too slow, and the caller got silence."""
    import asyncio
    id_, _ = begin(w); said = []

    class Ws:
        async def send_json(self, m): said.append(m)
    class Deaf:
        answer = None
        def close(self): pass
        async def hear(self, pcm): return self.answer, "Deepgram"
    monkeypatch.setitem(A.voice, "ears", Deaf()); s = A.Session(Ws(), id_)
    from saboot.agent.trace import Step as T, otel; Step = lambda: T(otel.INVALID_SPAN)
    lines = asyncio.run(s.answer(Step(), None, b"\0" * 64000, 0)); assert [u["phrase"] for u in lines] == ["REPEAT"]
    Deaf.answer = ""; assert asyncio.run(s.answer(Step(), None, b"\0" * 64000, 0)) == []  # a cough is not a turn
