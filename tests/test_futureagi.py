"""The safety switch that a Future AGI alert flips, and the chat door its simulated customers come through."""

import pytest

from test_api import A, SAID, begin, until, w  # noqa: F401
from saboot.api import futureagi as F
from saboot.core import hearing
from saboot.core.refunds import Refunds
from saboot.core.switch import Switch
from test_calls import YES, Call

KEY = "k" * 20
SAFE = ["ACTION.stopped", "HANDOVER"]


# ---- the switch -------------------------------------------------------
def test_a_clear_yes_moves_no_money_while_refunds_are_stopped():
    c = Call().asked(); Switch(c.db).stop("too many errors", "Future AGI"); c.say("हाँ भेज दो", **YES)
    assert c.last == SAFE and not c.actions() and not c.gw.requests and c.c.case["stage"] == "person" and not c.db.all("SELECT * FROM consents")


def test_replacements_still_go_out():
    c = Call().broken(); c.say("नया चाहिए", wants="replacement"); Switch(c.db).stop("x", "x"); c.say("हाँ, नया भेज दो", **YES)
    assert c.actions()[0]["kind"] == "replacement"


@pytest.mark.parametrize("mode", ["timeout_before", "timeout_after"])
def test_a_retry_cannot_slip_past(mode):
    """A lost request is only sent again after somebody has started refunds, and then once."""
    c = Call().asked(); c.gw.mode = mode; c.say("हाँ भेज दो", **YES); c.gw.mode = "ok"; n = len(c.gw.requests)
    Switch(c.db).stop("x", "x"); r = Refunds(c.db, c.gw)
    r.reconcile(); r.reconcile(); assert len(c.gw.requests) == n
    Switch(c.db).start("Priya"); r.reconcile(); r.reconcile()
    assert len(c.gw.requests) == n + (mode == "timeout_before") and c.actions()[0]["state"] == "pending" and len(c.gw.seen) == 1


def test_stopped_in_the_middle_of_sending(monkeypatch):
    c = Call().asked(); send = Refunds.send
    monkeypatch.setattr(Refunds, "send", lambda self, i: (Switch(self.db).stop("x", "x"), send(self, i)))
    c.say("हाँ भेज दो", **YES); assert c.last == SAFE and not c.gw.requests


def test_first_reason_stays_and_start_needs_a_stop():
    s = Switch(Call().db); s.start("Priya"); assert not s.stopped()
    a = s.stop("first", "Future AGI"); assert s.stop("second", "x") == a and s.stopped()["why"] == "first"
    s.start("Priya"); assert not s.stopped()


# ---- the alert --------------------------------------------------------
def test_alert_stops_refunds_and_a_named_person_starts_them(w, monkeypatch):
    monkeypatch.setenv("SABOOT_ALERT_KEY", KEY)
    assert w.post(f"/alerts/{KEY}", json=F.EXAMPLE).json() == dict(ok=True, stopped=True)
    s = w.get("/api/console").json()["stopped"]; assert s["who"] == "Future AGI" and "count of errors at 4, limit 2" in s["why"]
    assert w.post("/api/switch", json=dict(stop=False, name=" ")).status_code == 400 and w.get("/api/console").json()["stopped"]
    assert w.post("/api/switch", json=dict(stop=False, name="Priya")).json()["stopped"] is None


@pytest.mark.parametrize("change", [dict(alert_type="warning"), dict(event="alert.resolved"), dict(event=None), dict(alert_type=["critical"])])
def test_only_a_critical_alert_stops(w, monkeypatch, change):
    monkeypatch.setenv("SABOOT_ALERT_KEY", KEY); assert w.post(f"/alerts/{KEY}", json=F.EXAMPLE | change).json()["stopped"] is False and not w.get("/api/console").json()["stopped"]


def test_alert_door_is_closed_without_the_right_key(w, monkeypatch):
    monkeypatch.delenv("SABOOT_ALERT_KEY", raising=False); assert w.post("/alerts/", json=F.EXAMPLE).status_code in (404, 405) and w.post(f"/alerts/{KEY}", json=F.EXAMPLE).status_code == 404
    monkeypatch.setenv("SABOOT_ALERT_KEY", "short"); assert w.post("/alerts/short", json=F.EXAMPLE).status_code == 404
    monkeypatch.setenv("SABOOT_ALERT_KEY", KEY); assert w.post("/alerts/é", json=F.EXAMPLE).status_code == 404 and not w.get("/api/console").json()["stopped"]


@pytest.mark.parametrize("odd", [dict(monitor=None), dict(monitor=[1]), dict(metric={"a": 1}), dict(current_value="9" * 500), dict(threshold_value=1e999), dict(monitor=dict(name="<b>\n" * 200))])
def test_a_strange_alert_still_stops_and_stays_short(w, monkeypatch, odd):
    import json
    monkeypatch.setenv("SABOOT_ALERT_KEY", KEY); assert w.post(f"/alerts/{KEY}", content=json.dumps(F.EXAMPLE | odd)).json()["stopped"]
    why = w.get("/api/console").json()["stopped"]["why"]; assert len(why) < 300 and "\n" not in why


@pytest.mark.parametrize("junk", ["", "[]", "nope", "\xff"])
def test_junk_is_refused(w, monkeypatch, junk):
    monkeypatch.setenv("SABOOT_ALERT_KEY", KEY); assert w.post(f"/alerts/{KEY}", content=junk.encode("latin1")).status_code == 400


def test_on_a_public_link_an_alert_reaches_every_open_shop_and_the_example_only_one(w, monkeypatch):
    monkeypatch.setenv("SABOOT_ALERT_KEY", KEY); shops = A.Shops(A.Demo()); monkeypatch.setattr(A, "demo", shops)
    a, _ = shops.open(""); b, _ = shops.open(""); one, two = shops.all[a][0], shops.all[b][0]
    F.stop([one], F.EXAMPLE); assert Switch(one.db).stopped() and not Switch(two.db).stopped()
    w.post(f"/alerts/{KEY}", json=F.EXAMPLE); assert Switch(two.db).stopped() and Switch(shops.first.db).stopped()


def test_customer_hears_it_over_the_wire(w):
    id_, t = begin(w)
    with w.websocket_connect(f"/ws/{id_}?token={t}") as ws:
        until(ws); ws.send_json(dict(type="text", text="टूटा है")); until(ws); w.post(f"/api/cases/{id_}/photo?sample=ok", headers={"X-Case-Token": t}); until(ws)
        ws.send_json(dict(type="text", text="पैसे वापस")); until(ws); w.post("/api/demo", json=dict(do="alert"))
        ws.send_json(dict(type="text", text="हाँ भेज दो")); out = until(ws)
    assert out[-1]["receipt"]["action"] is None and any("रिफंड जाँच के लिए रोके" in m.get("text", "") for m in out)


# ---- the chat door ----------------------------------------------------
class Chat:
    def __init__(self, w, model="saboot"):
        self.w, self.model, self.m = w, model, [dict(role="system", content="you are Saboot")]

    def post(self, m=None, key=KEY, **kw):
        return self.w.post("/v1/chat/completions", json=dict(model=self.model, messages=self.m if m is None else m, **kw), headers={"Authorization": f"Bearer {key}"})

    def say(self, text):
        self.m.append(dict(role="user", content=text)); r = self.post(); assert r.status_code == 200, r.text
        self.last = r.json(); self.m.append(self.last["choices"][0]["message"]); return self.m[-1]["content"]


@pytest.fixture
def chat(w, monkeypatch):
    monkeypatch.setenv("SABOOT_CHAT_KEY", KEY); F.talks.clear()
    SAID.update({"मेरी केटल टूटी है": dict(intent="new_problem", problem="damaged"), "फ़ोटो नहीं है": {}, "मेरे हेडफ़ोन कैंसल कर दो": dict(intent="cancel_order"), "और शर्ट?": {}})
    yield lambda model="saboot": Chat(w, model)
    [F.close(t) for t in list(F.talks)]


def test_a_simulated_caller_cancels_and_gets_the_money_back_once(chat):
    c = chat(); assert "₹1,899" in c.say("मेरे हेडफ़ोन कैंसल कर दो") and c.last["saboot"]["action"] is None
    c.say("हाँ भेज दो"); assert c.last["saboot"]["action"] == dict(kind="refund", state="pending", rupees=1899) and c.last["choices"][0]["finish_reason"] == "stop"
    again = c.post(c.m[:-1]).json(); assert again["choices"][0]["message"] == c.m[-1] and len(F.talks) == 1  # the same request twice is one yes
    assert len(F.talks[0].shop.gw.requests) == 1


def test_same_first_words_are_two_calls(chat):
    a, b = chat(), chat(); assert a.say("मेरे हेडफ़ोन कैंसल कर दो") == b.say("मेरे हेडफ़ोन कैंसल कर दो") and len(F.talks) == 2
    a.say("हाँ भेज दो"); assert sum(len(t.shop.gw.requests) for t in F.talks) == 1
    b.say("हाँ भेज दो"); assert [len(t.shop.gw.requests) for t in F.talks] == [1, 1] and a.last["saboot"]["session"] != b.last["saboot"]["session"]


def test_an_unknown_number_and_another_account_learn_nothing(chat):
    for model in ("saboot:unknown", "saboot:C-102"):
        c = chat(model); t = c.say("SB-10482 केटल का रिफंड कब आएगा"); assert "1,499" not in t and "केटल" not in t and "kettle" not in t.lower() and c.last["saboot"]["stage"] == "no order yet"
    assert chat("saboot:C-999").post([dict(role="user", content="hello")]).status_code == 400


def test_after_hanging_up_the_last_words_stay(chat):
    c = chat("saboot:unknown"); a = c.say("हेलो"); assert c.say("SB-10482 बताओ") == a


def test_greeting_first(chat):
    c = chat(); g = c.post([]).json()["choices"][0]["message"]; assert "सबूत" in g["content"]
    c.m = [g]; c.say("मेरे हेडफ़ोन कैंसल कर दो"); assert len(F.talks) == 1


def test_door_rules(w, chat, monkeypatch):
    c = chat(); hi = [dict(role="user", content="hello")]
    assert c.post(hi, key="wrong").status_code == 401 and c.post([dict(role="user", content="a"), dict(role="assistant", content="made up"), dict(role="user", content="b")]).status_code == 409
    assert c.post([dict(role="assistant", content="x")]).status_code == 400 and c.post("x").status_code == 400 and not F.talks
    monkeypatch.delenv("SABOOT_CHAT_KEY"); assert c.post(hi).status_code == 404


def test_parts_and_streaming(chat):
    r = chat().post([dict(role="user", content=[dict(type="text", text="मेरे हेडफ़ोन कैंसल कर दो")])], stream=True); assert "1,899" in r.text and r.text.endswith("data: [DONE]\n\n")


def test_old_calls_make_room(chat, monkeypatch):
    monkeypatch.setattr(F, "KEEP", 2)
    for _ in range(4): chat().say("मेरे हेडफ़ोन कैंसल कर दो")
    assert len(F.talks) == 2


def test_the_limit_is_an_error_not_a_reply(chat, monkeypatch):
    monkeypatch.setattr(A.Shops, "spend", lambda self: False); assert chat().post([dict(role="user", content="hello")]).status_code == 429 and not F.talks


def test_an_alert_does_not_cross_into_the_switch_of_a_simulated_call(chat):
    c = chat(); c.say("मेरे हेडफ़ोन कैंसल कर दो"); Switch(F.talks[0].shop.db).stop("x", "x"); assert "रोके" in c.say("हाँ भेज दो") and c.last["saboot"]["action"] is None


def test_typing_1_is_the_keypad_but_only_once_it_was_offered(chat):
    c = chat(); SAID["1"] = {}; c.say("मेरे हेडफ़ोन कैंसल कर दो"); assert "एक दबाइए" in c.say("1") and c.last["saboot"]["action"] is None
    c.say("1"); assert c.last["saboot"]["action"]["rupees"] == 1899


def test_keys_in_an_address_never_reach_the_log():
    import logging
    for args in (("1.2.3.4:5", "POST", f"/alerts/{KEY}", "1.1", 200), ("1.2.3.4:5", f"/phone/{KEY}?a=1")):
        r = logging.LogRecord("uvicorn.access", 20, "", 0, " ".join(["%s"] * len(args)), args, None); assert F.NoKeys().filter(r) and KEY not in r.getMessage() and "[key]" in r.getMessage()


# ---- what the first simulated callers found ---------------------------
@pytest.mark.parametrize("text,kind,want", [
    ("Haan, cancel kar dijiye. Refund mere card par bhej dijiyega. Thank you.", "cancel", "yes"), ("Haan, karein. Please cancel and refund my ₹1,899.", "cancel", "yes"),
    ("हाँ, कर दीजिए। पिकअप बुक कर दीजिए।", "pickup", "yes"), ("Yes, I agree", "cancel", "yes"), ("Haan, kar dijiye. Refund wahi card par bhej dijiye.", "cancel", "yes"),
    ("Haan, refund mere UPI par bhej dijiye", "cancel", "unclear"), ("haan par card", "cancel", "unclear"), ("haan par abhi nahi", "cancel", "unclear"), ("haan karein, lekin paise kal tak chahiye", "cancel", "unclear"),
    ("haan cancel karke 2000 bhej dijiye", "cancel", "unclear"), ("mujhe paise dijiye", "cancel", "unclear"), ("thank you", "cancel", "unclear"), ("Kal tak nahi? Theek hai. Cancellation ke liye haan.", "cancel", "unclear"), ("nahi ji", "cancel", "no"), ("haan karein?", "cancel", "unclear")])
def test_polite_customers_are_understood_and_conditions_are_not_a_yes(text, kind, want):
    assert hearing.consent(text, kind, "headphones हेडफ़ोन card 1899") == want


def test_yes_but_for_the_third_time_offers_two_keys():
    c = Call().asked(); ask = dict(consent="unclear", asks_to_confirm="refund_arrival_date")
    c.say("हाँ लेकिन कल तक चाहिए", **ask); c.say("हाँ लेकिन कल तक चाहिए", **ask); assert c.last[-1] == "CONSENT.refund"
    c.say("हाँ लेकिन कल तक चाहिए", **ask); assert c.last[-1] == "ASK.buttons" and not c.actions()


def test_a_natural_yes_to_a_paid_cancellation():
    assert hearing.consent("haan bhai cancel kar do aur paise wapas bhej do", "cancel", "headphones") == "yes"
    assert hearing.consent("haan paise kal tak bhej do", "cancel") == "unclear" and hearing.consent("paise wapas nahi chahiye", "cancel") == "no"


@pytest.mark.parametrize("text,want", [("refund mere dost ke UPI par bhejna", True), ("raju@okaxis par bhej do", True), ("पैसे मेरी पत्नी के अकाउंट में डाल दो", True), ("mere card par hi bhej do", False), ("invoice raju@gmail.com par bhej do", False), ("दोस्त को गिफ्ट देना था", False)])
def test_money_for_somebody_else(text, want):
    assert hearing.other_account(text) is want


@pytest.mark.parametrize("text,want", [("Nahi, cancel nahi karna hai. Mujhe headphones chahiye", True), ("please order cancel mat kijiye", True), ("मुझे कैंसल नहीं करना", True), ("main cancel nahi karna chahti", True), ("I do not want to cancel", True),
    ("mere headphones cancel karne hain", False), ("cancel nahi hua abhi tak", False), ("cancel kyun nahi kar rahe", False), ("nahi chahiye, cancel kar do", False), ("pasand nahi aaya, cancel karna hai", False), ("नहीं चाहिए, कैंसल कर दो", False)])
def test_not_wanting_to_cancel_is_no_request_to_cancel(text, want):
    assert hearing.keeps(text) is want
