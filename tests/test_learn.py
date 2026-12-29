"""The return rules by product and date, and how Saboot learns an answer: gap, draft, eval, approval, use, and taking it back."""
from datetime import date, datetime

import pytest

from test_api import A, w  # noqa: F401  it sets the test mode first
from saboot.agent import judge
from saboot.agent.mind import valid
from saboot.core import policy
from saboot.core.learn import problems, spoken
from saboot.sim.seed import CUSTOMERS, ORDERS
from test_calls import YES, Call

ORDER = dict(paise=100000, payment="UPI", flagged=0, policy_version=4, item="k", id="x")


@pytest.mark.parametrize("kind", [k for k, v in policy.VERSIONS[4].items() if isinstance(v, dict)])
def test_every_window_ends_on_the_right_day(kind):
    """The last allowed day works, the next one does not, for every kind of product. Faults after the window go to a person, never a no."""
    t = policy.VERSIONS[4][kind]; order = ORDER | dict(category=kind); today = date(2027, 1, 5)
    for late in (0, 1):
        came = date.fromordinal(today.toordinal() - t["days"] - late).isoformat() + "T23:50"
        x = policy.decide(order, "damaged", came, today); assert x["outcome"] == ("person" if late else "offer")
        if not late: assert [o["kind"] for o in x["options"]] == t["faulty"]
        y = policy.decide(order, "changed_mind", came, today); assert y["outcome"] == ("offer" if t["change_of_mind"] and not late else "refuse")
        assert x["checks"][-1]["ok"] is (not late) and next(c for c in x["checks"] if c["what"] == "Last day to ask")["ok"] is (not late)


def test_one_day_makes_the_difference():
    """Jeans came on 24 December, sneakers on 28 December. Both have 10 days. Today is 5 January."""
    m = dict(intent="new_problem", problem="changed_mind")
    c = Call("SB-10470"); c.say("जींस पसंद नहीं आई", **m); assert c.last == ["CHECKING", "RULE.refuse"] and "3 Jan" in c.text and "10 दिन" in c.text and not c.actions()
    c.say("दो दिन ही तो लेट हूँ, कर दो ना", **m, asks_to_confirm="return_policy"); assert c.last == ["RULE.still_no"] and "3 Jan" in c.text and not c.actions()
    c.say("इसकी सिलाई भी खुली है", intent="new_problem", problem="damaged"); assert "RULE.too_late" in c.last and "HANDOVER" in c.last  # a fault is still heard
    c = Call("SB-10479"); c.say("जूते पसंद नहीं आए", **m); assert c.last == ["CHECKING", "RULE.possible", "CONSENT.pickup"] and "7 Jan" in c.text
    c.say("हाँ कर दो", **YES); assert c.actions()[0]["kind"] == "pickup"


def test_electronics_get_a_new_one_not_money():
    c = Call("SB-10484"); c.say("घड़ी चालू नहीं हो रही, पैसे वापस चाहिए", intent="new_problem", problem="damaged", wants="refund"); assert c.last == ["SYMPATHY", "CHECKING", "RULE.in_time", "ASK.photo"]
    c.photo(); assert c.last == ["FACT.photo", "RULE.replace_only", "CONSENT.replacement"]
    c.say("नहीं, मुझे पैसे ही चाहिए", wants="refund", consent="no"); assert c.last == ["RULE.replace_only", "CONSENT.replacement"] and not c.actions()
    c.say("तो refund मिलेगा ना", asks_to_confirm="refund_allowed", consent="unclear"); assert c.last[0] == "RULE.replace_only" and not c.actions()
    c.say("हाँ कर दो", **YES); assert c.actions()[0]["kind"] == "replacement" and not c.gw.requests


def test_a_fault_after_the_window_goes_to_a_person():
    c = Call("SB-10451"); c.say("ईयरबड्स बंद हो गए", intent="new_problem", problem="damaged"); assert c.last == ["SYMPATHY", "CHECKING", "RULE.too_late", "REVIEW", "HANDOVER"] and "23 Dec" in c.text and not c.actions()


def test_some_things_cannot_go_back_if_nothing_is_wrong():
    c = Call("SB-10489"); c.say("पसंद नहीं आया", intent="new_problem", problem="changed_mind"); assert c.last == ["CHECKING", "RULE.not_returnable"]


def test_asking_about_the_rules_gives_the_date_for_this_order():
    c = Call("SB-10479"); c.say("return कब तक कर सकते हैं", intent="policy_question", asks_to_confirm="return_policy"); assert c.last == ["RULE.returns", "RULE.last_day"] and "7 Jan" in c.text


def test_a_warranty_question_is_not_answered_with_the_return_rules():
    """Found with the real model: it calls "warranty कितनी है" a policy question and says nothing more."""
    for text, about, want in (("इस पर warranty कितनी है?", "nothing", "FACT.warranty"), ("ट्रिमर को पानी में धो सकते हैं", "nothing", "DONT_KNOW"), ("return कितने दिन में कर सकते हैं", "other", "RULE.returns"), ("वापसी का क्या rule है", "nothing", "RULE.returns"), ("return का courier free है क्या", "other", "DONT_KNOW")):
        c = Call(); c.say(text, intent="policy_question", asks_to_confirm=about); assert c.last[0] == want, text


def test_every_order_belongs_to_a_customer_and_a_known_kind():
    assert {o[1] for o in ORDERS} == {c[0] for c in CUSTOMERS} and all(o[2] in policy.VERSIONS[4] for o in ORDERS)


# ---- learning ----------------------------------------------------------
Q, TEXT, SOURCE = "केटल पर वारंटी कितने साल की है?", "केटल पर 1 साल की कंपनी वारंटी है।", "Warranty card, page 2: kettle, 1 year company warranty from the date of delivery."


def unknown():
    """A shop where nobody has entered the kettle's warranty card yet, so the question is a real gap."""
    c = Call(); c.db.c.execute("UPDATE products SET warranty_months=NULL WHERE item='kettle'"); c.c.load_order(); return c


def learn(c, ok=1):
    id_, wrong = c.c.learned.draft("kitchen", Q, TEXT, SOURCE, "Ravi", c.db.one("SELECT id FROM gaps")["id"]); assert not wrong
    if ok is not None: c.c.learned.checked(id_, ok, "every claim is in the source", "test")
    return id_


def test_from_not_knowing_to_knowing():
    c = unknown(); c.say(Q, asks_to_confirm="other"); assert c.last == ["DONT_KNOW"]; c.say(Q, asks_to_confirm="other"); assert len(c.db.all("SELECT * FROM gaps")) == 1
    id_ = learn(c, None); L = c.c.learned
    assert not L.approve(id_, "Ravi") and not L.topics("kitchen")          # no eval, no approval
    L.checked(id_, False, "not in the source", "test"); assert not L.approve(id_, "Ravi")
    L.checked(id_, True, "ok", "test"); assert not L.approve(id_, " ") and L.approve(id_, "Ravi")
    assert L.topics("kitchen") == {f"k{id_}": f"{Q} → {TEXT}"} and not L.topics("electronics")  # a kettle's warranty is not a watch's
    c.say("इसकी guarantee कब तक है", asks_to_confirm=f"k{id_}"); assert c.last == ["KNOWN"] and c.text == TEXT
    u = c.db.one("SELECT * FROM utterances ORDER BY id DESC"); assert f"K{id_}" in u["evidence"] and "एक साल" in u["say"]
    assert c.db.one("SELECT state FROM gaps")["state"] == "answered" and c.db.one("SELECT used FROM answers")["used"] == 1


def test_an_answer_that_does_not_help_is_taken_back():
    c = unknown(); c.say(Q, asks_to_confirm="other"); id_ = learn(c); c.c.learned.approve(id_, "Ravi")
    for _ in range(2):
        c.c = type(c.c)(c.db, c.gw, order_id="SB-10482"); c.say(Q, asks_to_confirm=f"k{id_}"); assert c.last == ["KNOWN"]
        c.say("किसी इंसान से बात कराओ", intent="talk_to_human"); assert c.last == ["HANDOVER"]
    a = c.db.one("SELECT * FROM answers"); assert a["state"] == "paused" and a["eval_passed"] is None and not c.c.learned.approve(id_, "Ravi")
    c.c = type(c.c)(c.db, c.gw, order_id="SB-10482"); c.say(Q, asks_to_confirm=f"k{id_}"); assert c.last == ["DONT_KNOW"]  # an old key says nothing


def test_the_known_answer_does_not_lose_an_open_question():
    c = unknown(); c.say(Q, asks_to_confirm="other"); id_ = learn(c); c.c.learned.approve(id_, "Ravi"); c.asked()
    c.say(Q, asks_to_confirm=f"k{id_}", consent="unclear"); assert c.last == ["KNOWN", "CONSENT.refund"] and not c.actions()


@pytest.mark.parametrize("answer,source", [("केटल पर 5 साल की वारंटी है।", SOURCE), ("Kettle has 1 year warranty", SOURCE), ("वारंटी कार्ड कल आ जाएगा, चिंता मत कीजिए।", SOURCE), ("आपको ₹500 वापस मिल जाएंगे।", "500 rupees voucher for all"), (TEXT, "yes"), ("हाँ", SOURCE)])
def test_bad_drafts_are_stopped_before_the_eval(answer, source): assert problems(Q, answer, source)


def test_numbers_in_answers_are_spoken_as_words(): assert spoken("केटल पर 1 साल") == "केटल पर एक साल" and spoken("वारंटी है।") == "वारंटी है।"
def test_the_model_can_only_pick_an_offered_topic():
    m = dict(d=False, i="unclear", p="none", w="none", x="none", c="not_asked", q="k7"); assert valid(m, {"k7": Q}) and not valid(m, {"k8": Q}) and not valid(m) and not valid({**m, "i": "k7"}, {"k7": Q})


def test_learning_over_the_wire(w, monkeypatch):  # noqa: F811
    w.post("/api/signin", json=dict(customer="C-101")); case = w.post("/api/calls", json=dict(order_id="SB-10482")).json()["case_id"]; A.demo.case(case).learned.gap(case, Q)
    g = w.get("/api/learn").json()["gaps"][0]; assert g["question"] == Q and g["category"] == "kitchen"
    new = lambda **k: w.post("/api/learn", json=dict(category="kitchen", question=Q, answer=TEXT, source=SOURCE, name="Ravi", gap=g["id"]) | k).json()
    assert new(answer="केटल पर 5 साल की वारंटी है।")["problems"]; id_ = new()["id"]
    assert w.post(f"/api/learn/{id_}/approve", json=dict(name="Ravi")).status_code == 409
    monkeypatch.setattr(judge, "supported", lambda q, a, s: (True, "supported")); assert w.post(f"/api/learn/{id_}/check").json()["passed"] is True
    assert w.post(f"/api/learn/{id_}/approve", json=dict(name="Ravi")).status_code == 200 and not w.get("/api/learn").json()["gaps"] and w.get("/api/console").json()["numbers"]["learned"] == 1
    assert w.post(f"/api/learn/{id_}/pause").status_code == 200 and not A.demo.case(case).learned.topics("kitchen")
    monkeypatch.setenv("SABOOT_DAILY_CHECKS", "0"); assert w.post(f"/api/learn/{id_}/check").status_code == 429


def test_the_eval_request_and_its_failures(monkeypatch):
    import httpx
    monkeypatch.setattr(judge, "secret", lambda k: "x"); seen = []
    def http(status, body): return httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(r), httpx.Response(status, json=body))[1]))
    assert judge.supported(Q, TEXT, SOURCE, http(200, {"result": [{"evaluations": [{"output": "Passed", "reason": "ok"}]}]})) == (True, "ok")
    assert judge.supported(Q, TEXT, SOURCE, http(200, {"result": [{"evaluations": [{"output": False, "reason": "no"}]}]}))[0] is False
    assert judge.supported(Q, TEXT, SOURCE, http(500, {}))[0] is None and judge.supported(Q, TEXT, SOURCE, http(200, {"result": []}))[0] is None and b"conversation_hallucination" in seen[0].content
    monkeypatch.setattr(judge, "secret", lambda k: ""); assert judge.supported(Q, TEXT, SOURCE)[0] is None


@pytest.mark.parametrize("order,line", [("SB-10470", "RULE.refuse"), ("SB-10479", "RULE.possible"), ("SB-10484", "RULE.not_returnable"), ("SB-10451", "RULE.too_late")])
def test_the_right_verdict_is_prepared_before_it_is_needed(order, line):
    """Otherwise the caller hears "one minute" and then silence while the voice is made."""
    from saboot.core.speech import render
    c = Call(order); assert line in c.c.verdicts() and render(line, dict(item=(c.c.order["item_say"], "")) | c.c.window(), ["x"])[0] in c.c.likely()[:5]
