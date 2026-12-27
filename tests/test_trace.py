"""Traces hold what Future AGI needs, hide private numbers, and never break a call. Also: visitors on a public link are kept apart."""
import json

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import saboot.api.app as A
from saboot.agent import trace
from test_api import SAID, begin, until, w  # noqa: F401


@pytest.fixture
def spans(w):  # after w, because starting the server also starts tracing
    x = InMemorySpanExporter(); trace.start(x); yield x; trace.stop()


def test_one_turn_is_one_trace_with_its_evidence(w, spans):
    id_, t = begin(w); SAID["कल आएगा?"] = dict(asks_to_confirm="refund_arrival_date")
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="टूटा है")); until(ws)
        w.post(f"/api/cases/{id_}/photo", content=b"\xff\xd8\xff1", headers={"X-Case-Token": t}); until(ws)
        for x in ("पैसे वापस", "हाँ भेज दो", "कल आएगा?"): ws.send_json(dict(type="text", text=x)); until(ws)
    S = spans.get_finished_spans(); roots = [s for s in S if s.name == "support_turn"]
    assert len(roots) == 5 and len({s.context.trace_id for s in roots}) == 5 and len({s.attributes["session.id"] for s in S}) == 1
    for s in S:
        assert s.attributes["gen_ai.span.kind"] and s.attributes["input.value"] and (s.name == "support_turn") == (s.parent is None)
        assert "Asha" not in json.dumps(dict(s.attributes), ensure_ascii=False)
    paid = [s for s in S if s.name == "payment_gateway"]; assert len(paid) == 1 and paid[0].context.trace_id == roots[3].context.trace_id
    last = roots[-1].attributes; assert "14 Jan" in last["output.value"] and "due 14 Jan 2027" in last["saboot.evidence"] and "today is 5 Jan 2027" in last["saboot.evidence"]
    assert A.demo.db.all("SELECT trace FROM turns")[-1]["trace"] == f"{roots[-1].context.trace_id:032x}"


@pytest.mark.parametrize("t,out", [("call me on 98765 43210", "call me on [number]"), ("card 4111-1111-1111-1111 है", "card [number] है"), ("asha.k@okhdfc पर भेजो", "[upi] पर भेजो"), ("a.b@mail.co.in", "[email]"),
    ("नौ आठ सात छह पाँच चार तीन दो एक शून्य", "[number]"), ("SB-10482 का ₹1,499 14 Jan 2027", "SB-10482 का ₹1,499 14 Jan 2027"), ("एक या दो दिन", "एक या दो दिन")])
def test_private_numbers_are_hidden(t, out): assert trace.mask(t) == out


def test_unreachable_tracing_does_not_break_a_call(w, monkeypatch):
    monkeypatch.setattr(trace, "secret", lambda name: "x")
    monkeypatch.setenv("FI_BASE_URL", "http://127.0.0.1:9"); assert "Future AGI" in trace.start()
    id_, t = begin(w)
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws: until(ws); ws.send_json(dict(type="text", text="टूटा है")); assert until(ws)[-1]["receipt"]["stage"] == "photo"
    trace._provider = None  # do not wait for retries


def test_public_visitors_have_their_own_shops(w, monkeypatch):
    monkeypatch.setattr(A, "PUBLIC", True); monkeypatch.setattr(A.demo, "TURNS", 1); a, b = TestClient(A.app), TestClient(A.app); a.get("/"); b.get("/")
    ia, ta = begin(a); assert b.get("/api/console").json()["cases"] == [] and b.get(f"/api/cases/{ia}", headers={"X-Case-Token": ta}).status_code == 404
    with a.websocket_connect(f"/ws/{ia}?token={ta}") as ws:
        until(ws); ws.send_json(dict(type="text", text="टूटा है")); until(ws); ws.send_json(dict(type="text", text="पैसे वापस")); assert ws.receive_json()["type"] == "limit"
    b.post("/api/demo", json=dict(do="reset")); assert len(a.get("/api/console").json()["cases"]) == 1
    monkeypatch.setattr(A.demo, "KEEP", 2); TestClient(A.app).get("/"); assert len(A.demo.all) == 2


def test_a_date_is_not_a_phone_number():
    """The policy check compares today with the last day, so the trace has to show both."""
    from saboot.agent.trace import mask
    assert mask('{"today": "2027-01-05"}') == '{"today": "2027-01-05"}'
    for number in ("98765 43210", "2027-0105-1234", "2027-01-05-1234", "2027-01-05 1234 5678", "+91 98765-43210"): assert "[number]" in mask(number), number
