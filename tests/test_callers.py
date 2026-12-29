"""Who may hear about an order: only the account it belongs to."""
import pytest

from saboot.core import callers
from saboot.sim.seed import CUSTOMERS, ORDERS
from test_api import A
from test_phone import KEY, Caller, actions, ring, w  # noqa: F401

STRANGERS = ["", "0", "anonymous", "+911111100000", "101", "+910000000999", "sip:asha@example.test"]


def test_the_same_phone_written_in_different_ways(w):
    for n in ("+910000000101", "00910000000101", "00000000101", "0000000101", "+91 00000-00101"): assert callers.account(A.demo.db, n) == "C-101", n
    for n in [*STRANGERS, None]: assert callers.account(A.demo.db, n) is None, n


def test_a_number_on_two_accounts_proves_nothing(w):
    A.demo.db.set("customers", "C-102", phone="+910000000101")
    assert callers.account(A.demo.db, "+910000000101") is None


def test_extra_numbers_come_from_the_server_only(w, monkeypatch):
    monkeypatch.setenv("SABOOT_CALLERS", "+91 11111 00000=C-103, 12=C-101, 1111100001=C-999"); assert callers.account(A.demo.db, "01111100000") == "C-103"
    assert callers.account(A.demo.db, "12") is None and callers.account(A.demo.db, "1111100001") is None


def test_no_demo_number_can_be_a_real_mobile(): assert all(callers.digits(c[4])[0] == "0" for c in CUSTOMERS)


@pytest.mark.parametrize("number", STRANGERS)
def test_a_stranger_hears_nothing_about_an_order(w, number):
    with ring(w) as ws:
        c = Caller(ws, False, number); c.until("free"); c.say("मेरा केटल टूटा है"); c.until("free")
        assert "FACT.order" not in c.heard
    assert not A.demo.db.all("SELECT 1 FROM cases") and not actions()


def test_another_customers_order_sounds_like_one_that_does_not_exist(w):
    with ring(w) as ws:  # Rohan asks about Asha's kettle, by name and by number
        c = Caller(ws, True, "+910000000102"); c.until("free"); c.say("मेरा केटल टूटा है"); c.until("free")
        for d in "482": c.key(d)
        c.until("free"); assert "FACT.order" not in c.heard
    assert not A.demo.db.all("SELECT 1 FROM cases")


def test_twilio_gets_the_number_handed_on(w):
    r = w.post(f"/phone/{KEY}", content="CallSid=1&From=%2B910000000101", headers={"Content-Type": "application/x-www-form-urlencoded"}); assert '<Parameter name="from" value="0000000101"/>' in r.text
    assert 'value=""' in w.post(f"/phone/{KEY}", content='From="/><Reject/>').text


def test_the_page_shows_and_opens_only_your_own_orders(w):
    w.cookies.clear(); r = w.get("/api/orders").json(); assert r["orders"] == [] and "phone" not in str(r)
    assert w.post("/api/calls", json=dict(order_id="SB-10482")).status_code == 404
    for who in {c[0] for c in CUSTOMERS}:
        assert w.post("/api/signin", json=dict(customer=who)).status_code == 200; mine = {o["id"] for o in w.get("/api/orders").json()["orders"]}; assert mine == {o[0] for o in ORDERS if o[1] == who}
        for o in ORDERS: assert (w.post("/api/calls", json=dict(order_id=o[0])).status_code == 200) is (o[1] == who)
    w.cookies.clear(); w.cookies.set("account", "C-101"); assert w.get("/api/orders").json()["orders"] == [] and w.post("/api/signin", json=dict(customer="C-999")).status_code == 404
