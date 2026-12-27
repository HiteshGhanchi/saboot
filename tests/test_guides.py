"""When a product does not work: steps from the manual, then the return window, then the warranty."""
import json

import pytest

from saboot.core import evidence, hearing, policy
from saboot.core.guides import OUTCOMES
from saboot.core.speech import P, render
from saboot.sim.seed import COMPANY
from tests.test_calls import YES, Call

FAILED, WORKED = dict(asks_to_confirm="fix_failed"), dict(asks_to_confirm="fix_worked")


class Help(Call):
    def dead(self, text="चल नहीं रहा", n=0, **m):
        key = sorted(k for k in self.c.topics() if k[0] == "g")[n]
        self.say(text, **{**dict(intent="new_problem", problem="damaged", asks_to_confirm=key), **m}); return self

    def out_of_steps(self, **m):
        self.dead(**m)
        while self.c.case["stage"] == "fixing": self.say("अब भी नहीं चल रहा", **FAILED)
        return self


def test_a_step_that_works_ends_the_problem_without_a_refund():
    c = Help("SB-10483").dead(); assert c.last == ["CHECKING.guide", "GUIDE.first", "GUIDE.step", "ASK.try"] and c.c.case["stage"] == "fixing"
    c.say("अभी नहीं चला", **FAILED); assert c.last == ["GUIDE.next", "ASK.try"]
    c.say("हाँ चल गया", **WORKED); assert c.last == ["GUIDE.fixed"] and not c.actions() and c.c.case["stage"] == "open"
    assert [t["worked"] for t in c.c.guides.of_case(c.c.id)] == [0, 1]


def test_in_the_window_a_new_one_and_only_after_yes():
    c = Help("SB-10483").out_of_steps(); assert c.last == ["GUIDE.failed", "CHECKING", "RULE.in_time", "CONSENT.replacement"] and not c.actions()
    c.say("हाँ भेज दो", **YES); assert c.actions()[0]["kind"] == "replacement" and c.db.one("SELECT stock FROM products WHERE item='air fryer'")["stock"] == 12


def test_in_the_window_money_when_they_ask_for_it():
    c = Help("SB-10483").out_of_steps(wants="refund"); assert c.last[-1] == "CONSENT.pickup"
    c = Help("SB-10483").out_of_steps(); c.say("नया नहीं, पैसे वापस", wants="refund"); assert c.last[-1] == "CONSENT.pickup"
    c.say("हाँ कर दो", **YES); assert c.actions()[0]["kind"] == "pickup"


def test_free_repair_after_the_window():
    c = Help("SB-10398").out_of_steps(); assert c.last[-2:] == ["RULE.warranty", "CONSENT.repair"] and "20 Oct 2027" in c.text and not c.actions()
    c.say("हाँ कर दो", **YES); assert c.last == ["ACTION.repair"] and c.actions()[0]["kind"] == "repair"
    c.say("कब आएगा service वाला", intent="delivery_status"); assert c.last == ["ACTION.repair"]


def test_no_means_no_repair(): c = Help("SB-10398").out_of_steps(); c.say("नहीं", consent="no"); assert c.last == ["ASK.change"] and not c.actions()


@pytest.mark.parametrize("order,line,rule", [("SB-10215", "RULE.warranty_over", "R-16"), ("SB-10481", "FACT.no_stock", "R-17"), ("SB-10488", "REVIEW", "R-3")])
def test_a_person_when_the_records_do_not_allow_it(order, line, rule):
    c = Help(order).out_of_steps(); assert line in c.last and c.last[-1] == "HANDOVER" and rule in c.c.case["owner"] and not c.actions()


def test_steps_can_be_refused(): c = Help("SB-10398").dead(); c.say("मुझसे नहीं होगा, ठीक करवा दो", asks_to_confirm="fix_skip"); assert c.last[-1] == "CONSENT.repair" and not c.c.guides.of_case(c.c.id)
def test_danger_stops_the_steps(): c = Help("SB-10483").dead(); c.say("इसमें से धुआँ निकल रहा है", **FAILED); assert c.last == ["SAFETY", "HANDOVER"]
def test_danger_never_gets_a_step(): c = Help("SB-10483").dead("चालू करते ही करंट लगा"); assert c.last == ["SAFETY", "HANDOVER"]
def test_a_person_at_any_time(): c = Help("SB-10483").dead(); c.say("किसी इंसान से बात कराओ", intent="talk_to_human"); assert c.last == ["HANDOVER"]
def test_time_to_try(): c = Help("SB-10483").dead(); c.say("रुको कर रहा हूँ", asks_to_confirm="fix_wait"); assert c.last == ["WAIT.fix"] and c.c.case["stage"] == "fixing"
def test_an_unclear_reply_repeats_the_step(): c = Help("SB-10483").dead(); c.say("क्या बोला", intent="unclear"); assert c.last == ["GUIDE.step", "ASK.try"]
def test_silence_asks_if_it_works(): c = Help("SB-10483").dead(); c.out(c.c.silent(1)); assert c.last == ["ASK.fixed"]
def test_broken_goes_to_the_photo(): c = Help("SB-10483").dead(); c.say("अरे इसकी टोकरी टूटी है", problem="damaged"); assert c.last[-1] == "ASK.photo"


def test_a_question_in_between_keeps_the_step():
    c = Help("SB-10483").dead(); c.say("वैसे कितने दिन में वापस हो सकता है", asks_to_confirm="return_policy"); assert c.last[-1] == "ASK.fixed" and c.c.case["stage"] == "fixing"


def test_steps_are_not_said_twice_in_one_call():
    c = Help("SB-10398").out_of_steps(); c.say("नहीं", consent="no"); c.dead(); assert c.last[-1] == "CONSENT.repair" and "GUIDE.step" not in c.last


def test_a_guide_belongs_to_its_product():
    c = Help("SB-10483"); other = next(k for k in c.c.guides.topics("wifi router")); c.say("चल नहीं रहा", intent="new_problem", problem="damaged", asks_to_confirm=other); assert "GUIDE.step" not in c.last
    assert not [k for k in Help("SB-10491").c.topics() if k[0] == "g"]  # not delivered, or no manual


def test_no_new_one_is_offered_when_there_is_none():
    c = Call("SB-10481"); c.say("स्पीकर टूटा आया", intent="new_problem", problem="damaged"); assert c.last[-1] == "HANDOVER" and "R-17" in c.c.case["owner"]


def test_a_step_that_works_more_often_is_said_first():
    c = Help("SB-10483"); g = c.c.guides; gid = int(next(k for k in g.topics("air fryer"))[1:]); a, b = g.steps(gid)
    for case in range(100, 103): g.tried(case, b["id"], True)
    for case in range(100, 102): g.tried(case, a["id"], False)
    assert [s["id"] for s in g.steps(gid)] == [b["id"], a["id"]]
    c.dead(); assert b["text"] in c.text


@pytest.mark.parametrize("order,line,words", [("SB-10398", "FACT.warranty", "20 Oct 2027"), ("SB-10215", "FACT.warranty_over", "10 Nov 2026"), ("SB-10484", "DONT_KNOW", "")])
def test_warranty_questions(order, line, words):
    c = Call(order); c.say("इस पर warranty कितनी है", intent="policy_question", asks_to_confirm="other"); assert c.last == [line] and words in c.text


def test_an_old_order_keeps_its_old_rules(): o = Call("SB-10398").c.order; assert o["policy_version"] == 3 and policy.terms(o)["days"] == 7


def test_every_claim_can_be_read_back():
    for order in ("SB-10483", "SB-10398", "SB-10215", "SB-10481"):
        c = Help(order).out_of_steps()
        for u in c.db.all("SELECT evidence FROM utterances"):
            for e in json.loads(u["evidence"]): assert evidence.record(c.db, c.c.order, e)


def test_the_company_file():
    for g in COMPANY["guides"]:
        assert g["item"] in COMPANY["products"] and g["steps"]
        for s in g["steps"]: assert not any("a" <= ch.lower() <= "z" for ch in s)  # the voice reads only Hindi letters


def test_the_voice_gets_no_digits():
    for order in ("SB-10398", "SB-10488"):
        c = Help(order).out_of_steps(); assert not any(ch.isdigit() for u in c.db.all("SELECT say FROM utterances") for ch in u["say"])


def test_likely_lines_are_the_lines_said():
    c = Help("SB-10483").dead(); ready = c.c.likely(); c.say("नहीं चला", **FAILED); assert c.db.one("SELECT say FROM utterances WHERE phrase='GUIDE.next'")["say"] in ready


def test_a_purifier_is_not_a_fire():
    """Found with the real model: "प्यूरीफायर" contains "फायर", so a dry tap was treated as an emergency."""
    for t in ("प्यूरीफायर से पानी नहीं आ रहा", "water purifier बंद है", "firewall की setting", "currently wifi बंद है"): assert not hearing.danger(t), t
    for t in ("फायर लग गई", "इसमें fire लग गया", "फ़ायर हो गया", "current लगा", "करंट लगा"): assert hearing.danger(t), t
