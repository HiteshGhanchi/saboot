"""Money moves once, whatever breaks. Promises survive 30 days."""
import itertools
from datetime import date, datetime, timedelta

import pytest

from saboot.core import policy
from saboot.core.db import DB
from saboot.core.refunds import Promises, Refunds
from saboot.sim.gateway import Gateway


class Clock:
    def __init__(self): self.t = datetime(2027, 1, 5, 11, 0)
    def __call__(self): return self.t


@pytest.fixture
def w(tmp_path):
    k = Clock(); db = DB(str(tmp_path / "t.db"), k)
    db.add("orders", id="SB-1", customer="Asha", item="kettle", item_say="केटल", paise=149900, payment="UPI", placed_at="2026-12-30", policy_version=3)
    case = dict(id=db.add("cases", order_id="SB-1", stage="open", opened_at=db.now()), order_id="SB-1")
    d = dict(id=db.add("decisions", case_id=case["id"], outcome="offer", at=db.now()))
    gw = Gateway(); return type("W", (), dict(k=k, db=db, case=case, d=d, gw=gw, r=Refunds(db, gw), p=Promises(db), opt={"kind": "refund", "paise": 149900}))


def act(w): return w.db.one("SELECT * FROM actions")


def test_happy(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); assert act(w)["state"] == "pending" and len(w.gw.requests) == 1


def test_second_start_and_second_send_do_nothing(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); b = w.r.start(w.case, w.d, 2, w.opt); w.r.send(b["id"])
    assert a["id"] == b["id"] and len(w.gw.requests) == 1


def test_other_case_cannot_refund_same_order(w):
    w.r.start(w.case, w.d, 1, w.opt)
    d2 = dict(id=w.db.add("decisions", case_id=2, outcome="offer", at="x")); assert w.r.start(dict(id=2, order_id="SB-1"), d2, 2, w.opt) is None
    assert w.r.start(dict(id=2, order_id="SB-1"), d2, 2, {"kind": "replacement"}) is None


@pytest.mark.parametrize("mode,requests", [("timeout_after", 1), ("timeout_before", 2)])
def test_timeout_asks_before_resending(w, mode, requests):
    a = w.r.start(w.case, w.d, 1, w.opt); w.gw.mode = mode; w.r.send(a["id"]); assert act(w)["state"] == "unknown"
    w.gw.mode = "down"; w.r.reconcile(); assert act(w)["state"] == "unknown"
    w.gw.mode = "ok"; w.r.reconcile(); assert act(w)["state"] == "pending" and len(w.gw.requests) == requests and len(w.gw.seen) == 1


@pytest.mark.parametrize("state,reached", [("saved", False), ("sent", False), ("sent", True)])
def test_crash_at_each_step(w, state, reached):
    a = w.r.start(w.case, w.d, 1, w.opt)
    if state == "sent": w.r.move(a["id"], "sent")
    if reached: w.gw.refund(a["idempotency_key"], 149900)
    Refunds(w.db, w.gw).reconcile(); assert act(w)["state"] == "pending" and len(w.gw.seen) == 1 and len(w.gw.requests) == 1


def test_events_in_every_order_and_twice(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); k = a["idempotency_key"]
    for order in itertools.permutations(["processed", "referenced"]):
        w.db.set("actions", a["id"], state="pending", bank_ref=None)
        for s in order:
            e = w.gw.make_event(k, s, "RFND5521" if s == "referenced" else None); w.r.event(e); assert w.r.event(e) == "duplicate"
        assert act(w)["state"] == "referenced" and act(w)["bank_ref"] == "RFND5521"


def test_failed_refund_goes_to_a_person_and_can_be_redone(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); w.r.event(w.gw.make_event(a["idempotency_key"], "failed"))
    assert w.db.one("SELECT stage FROM cases")["stage"] == "person" and w.r.left_to_refund("SB-1") == 149900


def test_wrong_amount_from_gateway_is_not_believed(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); e = w.gw.make_event(a["idempotency_key"], "processed") | {"paise": 100}
    assert w.r.event(e) == "amount differs" and act(w)["state"] == "pending"


def days(w, n, each=lambda d: None):
    out = []
    for _ in range(n): each(w.db.today()); out += [(w.db.today().isoformat(), x) for x in w.p.tick()]; w.k.t += timedelta(1)
    return out


def test_promise_dates_match_the_design(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); p = w.p.refund(a); assert (p["due_on"], p["check_on"]) == ("2027-01-14", "2027-01-12")


def test_promise_warns_first_when_there_is_no_proof(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); p = w.p.refund(a)
    assert days(w, 30) == [("2027-01-12", "late"), ("2027-01-14", "ask")] and w.db.one("SELECT state FROM promises")["state"] == "asked"
    w.p.answer(p["id"], False, w.r); assert w.db.one("SELECT stage FROM cases")["stage"] == "person"


def test_promise_with_reference_then_yes(w):
    a = w.r.start(w.case, w.d, 1, w.opt); w.r.send(a["id"]); p = w.p.refund(a)
    def ev(d):
        if d == date(2027, 1, 6): w.r.event(w.gw.make_event(a["idempotency_key"], "referenced", "RFND5521"))
    assert days(w, 12, ev) == [("2027-01-12", "reference"), ("2027-01-14", "ask")]
    assert w.p.answer(p["id"], True, w.r) and act(w)["state"] == "confirmed"


def test_legal_floor_is_never_refused():
    for reason, paise, pay, flag, ver, d in itertools.product([*policy.LEGAL_FLOOR, "none"], [100, 200_000, 200_001], ["UPI", "COD"], [0, 1], [4, 9], [None, "2025-01-01", "2027-01-04"]):
        x = policy.decide(dict(paise=paise, payment=pay, flagged=flag, policy_version=ver, item="k", id="x", category="kitchen"), reason, d, date(2027, 1, 5)); assert x["outcome"] != "refuse"
        if x["outcome"] == "offer":
            assert not flag and ver == 4
            if x["options"][0]["kind"] == "refund": assert paise <= 200_000 and pay != "COD"
            if reason in policy.NEEDS_PHOTO: assert set(x["must_say"]) == {"refund", "replacement"}


@pytest.mark.parametrize("d,want", [("2026-12-26", "offer"), ("2026-12-25", "refuse"), (None, "person")])
def test_changed_mind_window(d, want):
    order = dict(paise=100, payment="UPI", flagged=0, policy_version=4, item="k", id="x", category="kitchen"); assert policy.decide(order, "changed_mind", d, date(2027, 1, 5))["outcome"] == want
