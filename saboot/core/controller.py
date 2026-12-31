"""Runs one case. The model only says what it understood; this file decides what happens and what is said."""
import json
import secrets
from datetime import date, timedelta

from . import hearing, policy
from .dates import add_working
from .guides import OUTCOMES, Guides
from .learn import Learned, spoken
from .numbers import day, day_year, digits, number, rupees
from .refunds import BANK_DAYS, Promises, Refunds
from .speech import P, render
from .switch import Switch

FUTURE = hearing.W("आएगा आएंगे आयेगा जाएगा जाएंगे जायेगा मिलेगा मिलेंगे होगा aayega aaega ayega aayenge jayega jaega jayenge milega milenge hoga दिखेगा दिखेंगे पहुँचेगा पहुँचेंगे dikhega dikhenge pahunchega pahunchenge will")
PARCEL = hearing.W("parcel order delivery deliver पार्सल ऑर्डर डिलीवरी डिलीवर कूरियर courier सामान saman")
NO_PHOTO = hearing.W("नहीं नही ना nahi nahin no not बिना bina without cannot मुश्किल mushkil")
SHORT_PAID = hearing.W("कम kam कटे kate कट काट kat short less")


class Controller:
    look = staticmethod(lambda given, check: check())  # the server puts a trace step around every policy check

    def __init__(self, db, gateway, case_id=None, order_id=None):
        self.db, self.refunds, self.promises = db, Refunds(db, gateway), Promises(db)
        self.learned, self.guides = Learned(db), Guides(db)
        if case_id is None:
            case_id = db.add("cases", order_id=order_id, stage="open", opened_at=db.now())
        self.id = case_id
        self.load_order()
        if not db.one("SELECT 1 FROM facts WHERE case_id=?", case_id):
            self.fact("paid", self.order["paise"], "payment record", "recorded")
            for e in db.all("SELECT * FROM shipment_events WHERE order_id=? ORDER BY event_at", self.order["id"]):
                self.fact(e["event"], e["event_at"], e["reported_by"], "reported")

    # ---- small helpers -------------------------------------------------
    def load_order(self):
        """The order and what the shop knows about the product: warranty and stock."""
        self.order = self.db.one("SELECT o.*,p.sku,p.model,p.warranty_months,p.stock,p.restock_on,p.excludes FROM orders o JOIN cases c ON c.order_id=o.id LEFT JOIN products p ON p.item=o.item WHERE c.id=?", self.id)

    def topics(self):
        """What the model may recognise on this turn besides its usual form: approved answers, faults we have steps for, and how a step went."""
        stage, out = self.case["stage"], self.learned.topics(self.order["category"])
        if stage == "fixing":
            return out | OUTCOMES
        return out | (self.guides.topics(self.order["item"]) if stage in ("open", "photo") and self.get("delivered") else {})

    @property
    def case(self):
        c = self.db.one("SELECT * FROM cases WHERE id=?", self.id)
        c["data"] = json.loads(c["data"])
        return c

    @property
    def phone(self):
        """On a phone call there is no page: no buttons, and lines that mention a page are said differently."""
        return self.case["data"].get("channel") == "phone"

    def put(self, stage=None, **data):
        c = self.case
        self.db.set("cases", self.id, stage=stage or c["stage"], data=json.dumps({**c["data"], **data}, ensure_ascii=False))

    def fact(self, kind, value, source, strength):
        i = self.db.add("facts", case_id=self.id, kind=kind, value=str(value), source=source, strength=strength, at=self.db.now())
        self.db.c.execute("UPDATE facts SET superseded_by=? WHERE case_id=? AND kind=? AND id<? AND superseded_by IS NULL", (i, self.id, kind, i))
        return i

    def get(self, kind):
        return self.db.one("SELECT * FROM facts WHERE case_id=? AND kind=? AND superseded_by IS NULL", self.id, kind)

    def say(self, phrase, ev=(), **slots):
        n = self.db.one("SELECT COUNT(*) n FROM utterances WHERE case_id=? AND phrase=?", self.id, phrase)["n"]
        slots.setdefault("item", (self.order["item_say"], self.order["item"]))
        say, show = render(phrase, slots, ev, n, self.phone)
        i = self.db.add("utterances", case_id=self.id, act=phrase.split(".")[0], phrase=phrase, evidence=list(ev), say=say, show=show, at=self.db.now())
        return dict(id=i, act=phrase.split(".")[0], phrase=phrase, say=say, show=show, evidence=list(ev))

    def heard(self, utterance_id):
        """The page calls this only after the whole line has been played."""
        self.db.c.execute("UPDATE utterances SET heard=1 WHERE id=? AND case_id=?", (utterance_id, self.id))

    def was_heard(self, phrase):
        u = self.db.one("SELECT heard FROM utterances WHERE case_id=? AND phrase=? ORDER BY id DESC LIMIT 1", self.id, phrase)
        return bool(u and u["heard"])

    def decision(self):
        d = self.db.one("SELECT * FROM decisions WHERE case_id=? ORDER BY id DESC LIMIT 1", self.id)
        if d:
            for k in ("options", "must_say", "needs", "inputs", "checks"):
                d[k] = json.loads(d[k])
        return d

    def action(self):
        return self.db.one("SELECT * FROM actions WHERE case_id=? ORDER BY id DESC LIMIT 1", self.id)

    def amount(self):
        return rupees(self.order["paise"])

    def paid_by(self):
        return ("यू पी आई", "UPI") if self.order["payment"] == "UPI" else ("कार्ड", "card")

    def last_line(self):
        u = self.db.one("SELECT show FROM utterances WHERE case_id=? AND phrase NOT IN ('ASK.there','CLOSE.silence','FACT.order') ORDER BY id DESC LIMIT 1", self.id)
        return u["show"] if u else ""

    # ---- entry points --------------------------------------------------
    def greet(self):
        """A returning caller hears what is already true, not the first question again."""
        a = self.action()
        if a:
            return [*self.status(a), self.say("ASK.more")]
        return [self.say("GREET")]

    def turn(self, text, move, second=None, model="", ms=None, trace=""):
        """text: what the first listener heard. second: what the other listener heard, for one-word replies."""
        text, second = hearing.hide(hearing.tidy(text)), second and hearing.hide(second)
        self.db.add("turns", case_id=self.id, text=text, second_text=second, move=move or {}, model=model, ms=ms or {}, trace=trace, at=self.db.now())
        out = self._turn(text, move, second)
        return out or [self.say("ASK.more")]

    def likely(self):
        """Lines that may come next, so the voice can prepare them. Preparing is not saying: nothing is recorded or played."""
        stage, due = self.case["stage"], add_working(self.db.today(), BANK_DAYS)
        to = ("यू पी आई", "UPI") if self.order["payment"] == "UPI" else ("कार्ड", "card")
        s = dict(item=(self.order["item_say"], ""), amount=self.amount(), to=to, due=day(due), asked=("कल", ""), **self.window())
        if stage == "fixing":
            return self.likely_fix(s)
        names = {"open": [*self.verdicts(), "SYMPATHY", "ASK.photo", "CONSENT.pickup" if self.get("delivered") else "CONSENT.cancel"], "photo": ["OPTIONS"] + ["CONSENT.pickup"] * self.phone, "options": ["CONSENT.refund", "CONSENT.replacement"],
                 "consent": ["ACTION.pending", "ACTION.cancel", "ACTION.replacement", "ASK.change", "ASK.unclear", "WAIT.hold"], "sent": ["ANSWER.date_no", "ANSWER.date"]}.get(stage, [])
        phone = self.phone
        return [render(n, s, ["not said yet"], k, phone)[0] for n in names for k in range(len(P[n]))]

    def likely_fix(self, s):
        c = self.case["data"]
        rest = [x for x in self.guides.steps(c["guide"]) if x["id"] not in {t["id"] for t in self.guides.of_case(self.id)} | {c["step"]}]
        lines = [("GUIDE.fixed", s), ("ASK.try", s), *([("GUIDE.next", s | dict(step=(spoken(rest[0]["text"]), "")))] if rest else [("GUIDE.failed", s)])]
        return [render(n, x, ["not said yet"], 0, self.phone)[0] for n, x in lines]

    def verdicts(self):
        """The dates are known before the customer speaks, so only the lines that can be true for this order are prepared."""
        got = self.get("delivered")
        if not got or not policy.terms(self.order):
            return []
        return ["CHECKING", *(self.verdict(policy.decide(self.order, r, got["value"], self.db.today())) for r in ("changed_mind", "damaged"))]

    @staticmethod
    def verdict(x):
        """The line that says what the policy check found."""
        rule = x["rule"].split()[0]
        return {"R-6": "RULE.refuse", "R-12": "RULE.not_returnable", "R-11": "RULE.too_late", "R-7": "RULE.possible", "R-15": "RULE.warranty"}.get(rule, "RULE.in_time")

    def photo(self, check=None):
        """check: what agent/photo.py found. The wrong item, or no damage in sight: ask for a better photo, twice. Is it real: the first doubt asks for
        a new one with a code, the second goes to a person. Only a photo that passes both is proof."""
        c, x = self.case, check or {}
        if c["stage"] != "photo" or x.get("code") != c["data"].get("photo_code"):  # not asked for, or checked before the code was given out
            return []
        wrong, doubts, notes = x.get("wrong"), x.get("doubts", []), x.get("notes", [])
        self.db.add("photos", case_id=self.id, order_id=self.order["id"], print=x.get("print"), doubts=doubts, notes=notes, at=self.db.now())
        if doubts or notes:
            i = self.fact("photo_check", x.get("report") or "; ".join([*doubts, *notes]), "photo check", "contested" if doubts or wrong else "supporting")
        if wrong and (tries := c["data"].get("photo_tries", 0)) < 2:
            self.put(photo_tries=tries + 1)
            return [self.say("ASK.photo_" + wrong, [f"F{i}"]), *([self.ask_photo()] if x.get("code") else [])]
        if wrong or doubts and x.get("code"):
            return [self.say("REVIEW", [f"F{i}"]), self.person("the photo could not be confirmed", [f"F{i}"])]
        if doubts:
            self.put(photo_code=str(secrets.randbelow(900) + 100))
            return [self.ask_photo()]
        f = self.fact("photo", "received", "order page camera", "supporting")
        out = [self.say("FACT.photo", [f"F{f}"])]
        d = self.decision()
        if self.case["stage"] == "photo" and d:
            self.put("options")
            out += self.options(d)
        return out

    def ask_photo(self, again=False):
        code = self.case["data"].get("photo_code")
        if code:
            return self.say("ASK.photo_code", code=(" ".join(number(int(d)) for d in code), code))
        return self.say("ASK.photo_again" if again else "ASK.photo")

    def key(self, digit):
        """Phone keypad. It counts as an answer only after the question was heard to its end and the keys were explained."""
        c = self.case
        asked = {"consent": c["stage"] == "consent" and self.consent_phrase(c["data"]["choice"]), "read_back": "READ_BACK"}.get(c["stage"])
        if not asked:
            return []
        if not self.was_heard(asked):
            return [self.nudge()]
        if digit not in "12" or not c["data"].get("buttons"):
            self.put(buttons=True)
            return [self.say("ASK.buttons")]
        return self.tap(digit == "1", "keypad", f"pressed {digit}")

    def tap(self, yes, method="tap", said="tapped yes"):
        """Buttons on the signed-in page: no listening involved."""
        c = self.case
        if c["stage"] == "consent":
            return self.go(method, said) if yes else self.declined()
        if c["stage"] == "read_back":
            return self.amount_confirmed() if yes else self.amount_rejected(None)
        return []

    # ---- one turn ------------------------------------------------------
    def _turn(self, text, m, second):
        c = self.case
        if (m and m["danger"]) or hearing.danger(text):
            f = self.fact("danger", text, "customer", "stated")
            return [self.say("SAFETY", [f"F{f}"]), self.person("safety", [f"F{f}"])]
        if hearing.secret(text):
            warn = self.say("SAFETY.secret", ["rule: no OTP, PIN or card number by voice"], codes=("ओ टी पी, पिन, सी वी वी", "OTP, PIN, CVV"))
            more = m is None or not hearing.only_secret(text) and (m["problem"] != "none" or m["wants"] != "none" or m["intent"] not in ("answer_to_agent", "small_talk", "unclear"))
            return [warn, *(self._rest(text, m, second) if more else [self.nudge()])]
        return self._rest(text, m, second)

    def nudge(self):
        """Says again what the call is waiting for. In front of a yes or no it repeats the whole question,
        so a "haan" can only mean yes to that."""
        c = self.case
        if c["stage"] == "consent":
            return self.ask_consent(c["data"]["choice"])
        if c["stage"] == "fixing":
            return self.say("ASK.fixed")
        if c["stage"] == "read_back":
            h = self.pending_value(); p = int(h["value"])
            return self.say("READ_BACK", [f"H{h['id']}"], amount=rupees(p), spelled=(digits(p // 100), " ".join(str(p // 100))))
        return self.say("ASK.more")

    def silent(self, times):
        """Nobody has spoken for a while. After two tries the call ends and the case stays as it is."""
        if times > 2:
            return [self.say("CLOSE.silence")]
        return [self.nudge() if self.case["stage"] in ("consent", "read_back", "fixing") else self.say("ASK.there")]

    def _rest(self, text, m, second):
        c = self.case
        if m is None:  # no model answered
            return [self.person("the language model is not available", ["system"])]
        if m["intent"] == "talk_to_human" or m["wants"] in ("human", "callback"):
            known = c["data"].get("known")
            if known:  # the last thing said was a learned answer, and it was not enough
                self.learned.did_not_help(known); self.put(known=None)
            return [self.person("customer asked for a person", ["customer request"])]
        if c["data"].get("known") and m["asks_to_confirm"] != f"k{c['data']['known']}":
            self.put(known=None)
        if c["stage"] == "read_back":
            return self.read_back_reply(text, second)

        if hearing.other_language(text):
            return [self.say("NO_CLAIM.language")]
        if hearing.other_account(text) and m["intent"] != "payment_problem" and c["stage"] != "person":
            if self.order["payment"] == "COD":
                return [self.person("cash on delivery, needs a payout link", ["orders.payment"])]
            rule = self.say("RULE.same_source", ["rule: refunds go to the original payment method"], to=self.paid_by())
            return [rule, self.nudge()] if c["stage"] == "consent" else [rule]
        if m["asks_to_confirm"] == "nothing" and m["problem"] == "none" and hearing.asks_if_human(text):
            m = {**m, "intent": "answer_to_agent", "asks_to_confirm": "is_agent_human"}
        a, w = self.action(), set(hearing.words(text))
        if a and a["kind"] == "refund" and m["asks_to_confirm"] == "refund_already_done" and w & FUTURE and hearing.date(text, self.db.today(), future=True):
            m = {**m, "asks_to_confirm": "refund_arrival_date"}  # "will it show by tomorrow" is not "has it come"
        if a and a["kind"] == "refund" and w & FUTURE and not w & PARCEL and "delivery" in m["intent"] + m["asks_to_confirm"]:
            m = {**m, "intent": "refund_status", "asks_to_confirm": "refund_arrival_date"}  # nothing else is on its way, so "will it come" means the money
        if a and a["kind"] in ("replacement", "pickup", "repair") and w & FUTURE and ("delivery" in m["intent"] + m["asks_to_confirm"] or hearing.date(text, self.db.today(), future=True)):
            now = self.status(a)  # they mean the new item or the pickup, not the parcel that already came
            return [now[0], self.say("ANSWER.no_new_date", [f"A{a['id']}"]), *now[1:]] if a["kind"] == "replacement" else now
        if c["stage"] == "fixing":
            tried = self.fixing(m)
            if tried:
                return tried
        guide = self.guides.find(m["asks_to_confirm"], self.order["item"])
        if m["asks_to_confirm"] in OUTCOMES or guide:
            m = {**m, "asks_to_confirm": "nothing"}
        if guide and c["stage"] in ("open", "photo") and self.get("delivered"):
            self.put(wants=m["wants"], avoid=m["does_not_want"])
            return self.help(guide)
        if m["asks_to_confirm"][:1] == "k":  # a question the team has answered and approved
            m = {**m, "intent": "answer_to_agent", "asks_to_confirm": m["asks_to_confirm"] if self.learned.answer(m["asks_to_confirm"], self.order["category"]) else "other"}
        if m["intent"] == "policy_question" and m["asks_to_confirm"] in ("nothing", "other"):
            m = {**m, "asks_to_confirm": "return_policy" if hearing.about_returns(text, m["asks_to_confirm"] == "other") and not hearing.store_credit(text) else "other"}
        d = self.decision()
        if d and d["outcome"] == "refuse" and c["stage"] == "open" and m["problem"] in ("none", "changed_mind") and (m["asks_to_confirm"] in ("return_policy", "refund_allowed") or m["problem"] == "changed_mind" or m["wants"] in ("refund", "replacement") or m["asks_to_confirm"] == "nothing" and (m["intent"] == "cancel_order" or hearing.pleads(text))):
            late = d["rule"].startswith("R-6")  # they press on after a no: the answer to them, not the rule book again
            return [self.say("RULE.still_no" if late else "RULE.not_returnable", [f"D{d['id']}"], **self.window())]
        info = self.information(m)
        if info:
            return info
        answers = self.answers(m["asks_to_confirm"], text) if m["asks_to_confirm"] != "nothing" else []
        if c["stage"] == "person":
            return answers or [self.person("already with a person", ["customer request"])]
        if c["stage"] in ("sent", "closed"):
            if m["intent"] == "not_received" or m["problem"] == "not_received":
                f = self.fact("money", "customer says it has not arrived", "customer", "stated")
                return [self.say("CONTESTED.money", [f"F{f}"]), *(answers or self.status(self.action()))]
            if answers:
                return answers
            return self.status(self.action()) if m["intent"] in ("refund_status", "delivery_status") else [self.say("CLOSE")]
        if c["stage"] == "consent":
            return self.consent_reply(text, m, second, answers)
        if c["stage"] == "fixing" and m["problem"] not in ("damaged", "wrong_item", "missing_item"):  # anything else: the same step again
            return [*answers, self.say("ASK.fixed")] if answers else self.step(self.db.one("SELECT * FROM guide_steps WHERE id=?", c["data"]["step"]), "GUIDE.step")

        v = hearing.values(text)
        if v and set(hearing.words(text)) & SHORT_PAID and m["asks_to_confirm"] == "nothing":
            return self.read_back(v[-1] * 100, 1)
        if c["stage"] == "open" and m["problem"] != "none" or c["stage"] == "photo" and hearing.nothing_wrong(text):
            why = hearing.real_reason(text, m["problem"], c["data"].get("asked_taste"))
            if why is None:
                self.put(asked_taste=True)
                return [*answers, self.say("ASK.problem")]
            m = {**m, "problem": why}
        if m["problem"] != "none" and c["stage"] in ("open", "photo", "fixing") and m["problem"] != c["data"].get("reason"):
            return [*answers, *self.decide(m["problem"], m, text)]
        if c["stage"] == "options":
            return [*answers, *self.choose(m, text)]
        if c["stage"] == "photo":
            if self.phone and set(hearing.words(text)) & NO_PHOTO and not answers:
                return self.no_photo()
            return [*answers, self.ask_photo(again=True)]
        if answers:
            return answers
        if m["intent"] == "not_received":
            return self.delivery(m, text)
        if m["intent"] == "refund_status":
            return [self.say("ANSWER.no_refund_yet", ["actions: none"]), self.say("ASK.problem")]
        if m["intent"] == "cancel_order" and hearing.keeps(text):
            return [self.say("ASK.change")]
        if m["intent"] == "cancel_order":
            return [self.say("ASK.problem")] if self.get("delivered") else self.decide("cancel", m, text)
        if m["wants"] in ("refund", "replacement") or m["intent"] == "new_problem":
            self.put(wants=m["wants"])
            return [self.say("ASK.problem")]
        if m["intent"] == "small_talk":
            return [self.say("ASK.topic")]
        return self.not_understood()

    def information(self, m):
        """Topics that only need a true answer. They work at any point in the call and do not disturb what is open."""
        i, stage = m["intent"], self.case["stage"]
        out = None
        if i == "delivery_status" and not (m["asks_to_confirm"].startswith("refund") and (stage == "consent" or stage in ("sent", "closed") and self.action()["kind"] == "refund")):
            out = self.delivery(None, "")
        elif i == "policy_question" and m["asks_to_confirm"] in ("return_policy", "refund_allowed"):
            out = self.rule()
        elif i == "invoice":
            no = self.order["invoice"]
            out = [self.say("FACT.invoice", [f"invoice {no}"])] if no else [self.say("FACT.no_invoice", ["invoice: none"])]
            self.put(show="invoice" if no else None)
        elif i == "change_address":
            f = self.get("shipped")
            out = [self.say("RULE.address_late", [f"F{f['id']}"]), self.person("address change after shipping", [f"F{f['id']}"])] if f else [self.say("ASK.address")]
            self.put(show=None if f else "address")
        elif i == "payment_problem":
            pay = self.db.all("SELECT * FROM payments WHERE order_id=? AND state='captured'", self.order["id"])
            if len(pay) == 1:
                out = [self.say("FACT.one_payment", [pay[0]["id"]], amount=rupees(pay[0]["paise"])), self.person("customer reports a payment problem", [pay[0]["id"]])]
            elif pay:
                ids = [p["id"] for p in pay]
                out = [self.say("FACT.two_payments", ids, amount=rupees(pay[0]["paise"]), count=(digits(len(pay)), str(len(pay)))), self.person("charged more than once", ids)]
        if out and stage == "consent" and self.case["stage"] == "consent":
            out.append(self.ask_consent(self.case["data"]["choice"]))
        return out

    def address(self, text):
        """Typed on the signed-in page, never spoken. Checked again here because the parcel may have left meanwhile."""
        if self.db.one("SELECT 1 FROM shipment_events WHERE order_id=? AND event='shipped'", self.order["id"]) or not 10 <= len(text.strip()) <= 300:
            return False
        self.db.set("orders", self.order["id"], address=text.strip())
        self.fact("address", "changed on the page", "customer, signed in", "recorded")
        self.put(show=None)
        return True

    def not_understood(self):
        n = self.case["data"].get("lost", 0) + 1
        self.put(lost=n)
        return [self.say("REPEAT")] if n < 3 else [self.person("not understood three times", ["turns"])]

    # ---- not working: the steps from the manual first -------------------
    def help(self, guide):
        """Danger has already been ruled out. The customer can refuse the steps at any time, and nothing is lost by trying them."""
        s = self.guides.next(self.id, guide["id"])
        if not s:
            return self.not_working()
        self.fact("reason", "not_working", "customer", "stated")
        self.fact("symptom", guide["symptom"], "customer", "stated")
        self.put("fixing", guide=guide["id"], reason=None)
        return [self.say("CHECKING.guide"), self.say("GUIDE.first", [f"G{s['id']}"]), *self.step(s, "GUIDE.step")]

    def step(self, s, phrase):
        self.put("fixing", step=s["id"])
        return [self.say(phrase, [f"G{s['id']}"], step=(spoken(s["text"]), s["text"])), self.say("ASK.try")]

    def fixing(self, m):
        """What came of the step. None when they said something else."""
        c, q = self.case["data"], m["asks_to_confirm"]
        if q == "fix_wait":
            return [self.say("WAIT.fix")]
        if q == "fix_worked" or q == "nothing" and m["consent"] == "yes":
            self.guides.tried(self.id, c["step"], True)
            f = self.fact("fixed", "works after the step", "customer", "stated")
            self.put("open", reason=None)
            return [self.say("GUIDE.fixed", [f"G{c['step']}", f"F{f}"])]
        for k, at in (("wants", ("refund", "replacement")), ("does_not_want", ("refund", "replacement"))):
            if m[k] in at:
                self.put(**{"wants" if k == "wants" else "avoid": m[k]})
        if q == "fix_skip" or q == "nothing" and m["wants"] in ("refund", "replacement"):
            return self.not_working()
        if q != "fix_failed" and not (q == "nothing" and m["consent"] == "no"):
            return None
        self.guides.tried(self.id, c["step"], False)
        s = self.guides.next(self.id, c["guide"])
        return self.step(s, "GUIDE.next") if s else [self.say("GUIDE.failed", [f"G{x['id']}" for x in self.guides.of_case(self.id)]), *self.not_working()]

    def not_working(self, prefer=None):
        """The steps did not help, or the customer does not want them: return window first, then the warranty."""
        c, came = self.case["data"], self.get("delivered")
        prefer = prefer or (c.get("wants") if c.get("wants") in ("refund", "replacement") else {"replacement": "refund", "refund": "replacement"}.get(c.get("avoid")))
        self.load_order()
        x = self.look(dict(order=self.order["id"], item=self.order["item"], category=self.order["category"], reason="not_working", delivered=came["value"], today=self.db.today().isoformat()),
                      lambda: policy.decide(self.order, "not_working", came["value"], self.db.today(), prefer=prefer))
        d = self.record(x); ev = [f"D{d}", f"F{came['id']}", "product"]
        self.put("open", reason="not_working")
        rule = x["rule"].split()[0]
        if x["outcome"] == "person":
            why = {"R-16": "RULE.warranty_over", "R-17": "FACT.no_stock"}.get(rule)
            return [*([self.say("CHECKING")] if why else []), self.say(why, ev, **self.window()) if why else self.say("REVIEW", [f"D{d}"]), self.person(x["rule"], [f"D{d}"])]
        kind = x["options"][0]["kind"]
        only = [self.only(self.decision())] if kind == "replacement" and "refund" not in policy.terms(self.order)["faulty"] else []
        return [self.say("CHECKING"), self.say(self.verdict(x), ev, **self.window()), *only, self.ask_consent(kind)]

    # ---- deciding ------------------------------------------------------
    def decide(self, reason, m, text):
        f = self.fact("reason", reason, "customer", "stated")
        delivered = self.get("delivered")
        if reason == "not_received":
            return self.delivery(m, text)
        if reason == "late" and not (delivered or self.is_late()):
            return self.delivery(None, text)
        x = self.look(dict(order=self.order["id"], item=self.order["item"], category=self.order["category"], reason=reason, delivered=delivered and delivered["value"], today=self.db.today().isoformat()),
                      lambda: policy.decide(self.order, reason, delivered and delivered["value"], self.db.today(), bool(self.get("shipped"))))
        d = self.record(x)
        self.put(reason=reason, wants=m["wants"], avoid=m["does_not_want"])
        if x["outcome"] == "refuse":
            self.put("open")
            return [self.say("CHECKING"), self.say(self.verdict(x), [f"D{d}", f"F{delivered['id']}"], **self.window())]
        if x["outcome"] == "person":
            shipped = reason == "cancel" and self.get("shipped")  # say why it cannot simply be cancelled
            if x["rule"].startswith("R-11"):
                return [self.say("SYMPATHY"), self.say("CHECKING"), self.say("RULE.too_late", [f"D{d}", f"F{delivered['id']}"], **self.window()), self.say("REVIEW", [f"D{d}"]), self.person(x["rule"], [f"D{d}"])]
            why = self.say("FACT.shipped", [f"F{shipped['id']}"], date=day(date.fromisoformat(shipped["value"][:10]))) if shipped else self.say("SYMPATHY")
            return [why, self.say("REVIEW", [f"D{d}"]), self.person(x["rule"], [f"D{d}"])]
        looked = [self.say("CHECKING"), self.say(self.verdict(x), [f"D{d}", f"F{delivered['id']}"], **self.window())] if delivered else []
        if not x["needs"]:  # one clear thing to do, so ask for permission straight away
            return [*(self.delivery(None, text) if reason == "late" else []), *looked, self.ask_consent(x["options"][0]["kind"])]
        if not self.get("photo"):
            self.put("photo")
            return [self.say("SYMPATHY"), *looked, self.ask_photo()]
        self.put("options")
        return [self.say("SYMPATHY"), *looked, *self.options(self.decision())]

    def record(self, x):
        return self.db.add("decisions", case_id=self.id, inputs=x["inputs"], outcome=x["outcome"], options=x["options"], must_say=x["must_say"], needs=x["needs"], checks=x["checks"],
                           rule=x["rule"], policy_version=self.order["policy_version"], at=self.db.now())

    def window(self):
        """The dates and words the policy lines need, all taken from the order, the courier record and the policy file."""
        t, delivered = policy.terms(self.order), self.get("delivered")
        if not t:
            return {}
        out = dict(kind=(t["say"], t["say"]), days=(number(t["days"]), str(t["days"])), today=day(self.db.today()))
        if not delivered:
            return out
        w = policy.warranty_until(self.order, delivered["value"])
        if w:
            out |= dict(months=(number(self.order["warranty_months"]), str(self.order["warranty_months"])), wuntil=day_year(w))
        return out | dict(date=day(date.fromisoformat(delivered["value"][:10])), until=day(policy.last_day(self.order, delivered["value"])))

    def no_photo(self):
        """The caller cannot send a photo: offer a pickup, where the item is checked."""
        old, delivered = self.decision(), self.get("delivered")
        x = policy.decide(self.order, old["inputs"]["reason"], delivered and delivered["value"], self.db.today(), bool(self.get("shipped")), can_photo=False)
        d = self.record(x)
        return [self.ask_consent("pickup")] if x["options"] else [self.say("REVIEW", [f"D{d}"]), self.person(x["rule"], [f"D{d}"])]

    def options(self, d):
        if len(d["options"]) == 1:
            return [self.only(d), self.ask_consent(d["options"][0]["kind"])]
        return [self.say("OPTIONS", [f"D{d['id']}", f"F{self.get('paid')['id']}"], amount=self.amount())]

    def only(self, d):
        """The policy gives one thing for a fault in this kind of product. Said before asking, so nobody thinks they chose it."""
        return self.say("RULE.replace_only" if d["options"][0]["kind"] == "replacement" else "RULE.refund_only", [f"D{d['id']}"], **self.window())

    def choose(self, m, text):
        d = self.decision()
        if len(d["options"]) == 1:
            return self.options(d)
        if not self.was_heard("OPTIONS"):  # interrupted: a choice counts only after both options were heard
            return self.options(d)
        want = m["wants"] if m["wants"] in ("refund", "replacement") else None
        if m["does_not_want"] in ("refund", "replacement") and (want is None or want == m["does_not_want"]):
            want = {"refund": "replacement", "replacement": "refund"}[m["does_not_want"]]
        return [self.ask_consent(want)] if want else [] if m["asks_to_confirm"] != "nothing" else [self.say("ASK.choice")]

    def ask_consent(self, kind):
        d = self.decision()
        x = self.case["data"]
        self.put("consent", choice=kind, unsure=0, held=False, aside=x.get("aside", 0) if self.case["stage"] == "consent" and x.get("choice") == kind else 0)
        to = self.paid_by()
        return self.say(self.consent_phrase(kind), [f"D{d['id']}"], amount=self.amount(), to=to)

    def consent_phrase(self, kind):
        if kind == "refund" and self.decision()["inputs"]["reason"] in ("cancel", "late"):
            return "CONSENT.cancel"
        return {"cancel": "CONSENT.cancel_cod"}.get(kind, f"CONSENT.{kind}")

    def consent_reply(self, text, m, second, answers):
        kind = self.case["data"]["choice"]
        d = self.decision(); both = len(d["options"]) > 1
        if d["inputs"]["reason"] == "not_working" and kind != "repair":  # one offer at a time here, so a different wish is worked out afresh
            want = m["wants"] if m["wants"] in ("refund", "replacement") else {"replacement": "refund", "refund": "replacement"}.get(m["does_not_want"])
            if want and want != ("refund" if kind == "pickup" else kind):
                return self.not_working(want)
        other = m["wants"] if both and m["wants"] in ("refund", "replacement") and m["wants"] != kind else None
        if other or (both and m["does_not_want"] == kind):
            return [*answers, self.ask_consent(other or {"refund": "replacement", "replacement": "refund"}[kind])]
        if not both and {kind, m["wants"]} == {"refund", "replacement"} and self.decision()["needs"]:
            return self.options(self.decision())  # they ask for the one the policy does not give
        if answers:
            n = self.case["data"].get("aside", 0) + 1
            self.put(aside=n)
            if n >= 3:  # "yes, but promise me tomorrow", for the third time. Two keys end the circle
                self.put(buttons=True)
                return [*answers, self.say("ASK.buttons")]
            return [*answers, self.ask_consent(kind)]
        named = dict(kind="cancel" if self.consent_phrase(kind).startswith("CONSENT.cancel") else kind, item=f"{self.order['item']} {self.order['item_say'] or ''} {self.paid_by() or ''} {self.order['paise'] // 100}")
        code = hearing.consent(text, **named)
        thinking = m["consent"] == "unclear" and hearing.undecided(text)
        if code == "no" and not thinking or m["consent"] == "no":
            return self.declined()
        if hearing.waits(text) or thinking:
            self.put(held=True)
            return [self.say("WAIT.hold")]
        clear = said_yes = code == "yes" and m["consent"] == "yes"
        if clear and self.case["data"].get("held"):
            return [self.ask_consent(kind)]  # "ready" after a pause is not yet a yes to the question
        if clear and hearing.one_word(text):
            clear = said_yes = bool(second) and hearing.consent(hearing.tidy(second), **named) == "yes"
        if clear and not self.was_heard(self.consent_phrase(kind)):
            clear = False
        if clear:
            return self.go("voice", text)
        n = self.case["data"].get("unsure", 0) + 1
        if n >= 2:
            self.put(unsure=n, buttons=True)
            return [self.say("ASK.buttons")]
        again = self.ask_consent(kind)
        self.put(unsure=n, **({"buttons": True} if self.phone and not said_yes else {}))  # on a phone the repeat explains the keys
        return [again] if said_yes else [self.say("ASK.unclear"), again]

    def declined(self):
        self.put("options" if len(self.decision()["options"]) > 1 else "open", choice=None, buttons=False, reason=None)
        return [self.say("ASK.change")]

    # ---- acting --------------------------------------------------------
    def go(self, method, said):
        """Consent is tied to one decision. The decision is worked out again before any money moves."""
        d, kind = self.decision(), self.case["data"]["choice"]
        delivered = self.get("delivered"); self.load_order()
        shipped = self.db.one("SELECT 1 FROM shipment_events WHERE order_id=? AND event='shipped'", self.order["id"])
        now = policy.decide(self.order, d["inputs"]["reason"], delivered and delivered["value"], self.db.today(), bool(shipped), not d["inputs"].get("no_photo"), d["inputs"].get("prefer"))
        option = next((o for o in now["options"] if o["kind"] == kind), None)
        if now["options"] != d["options"] or not option:
            return [self.say("REVIEW", [f"D{d['id']}"]), self.person("the decision changed before sending", [f"D{d['id']}"])]
        if kind == "refund" and Switch(self.db).stopped():
            return self.held_back()
        n = self.db.add("consents", case_id=self.id, decision_id=d["id"], option=kind, method=method, said=said, at=self.db.now())
        a = self.refunds.start(self.case, d, n, option)
        if a is None:
            return [self.person("this order already has a refund or replacement", ["actions"])]
        self.put("sent", buttons=False)
        if d["inputs"]["reason"] in ("cancel", "late"):
            self.db.set("orders", self.order["id"], status="cancelled")
        if kind == "refund":
            self.refunds.send(a["id"])
            a = self.action()
            if a["state"] == "saved":  # stopped between the check above and the request
                return self.held_back()
            if a["state"] in ("pending", "processed"):
                self.promises.refund(a)
        elif kind == "pickup":
            self.promises.other(self.id, "pickup", "pickup slot from the courier", 2, "returns team")
        elif kind == "repair":
            self.promises.other(self.id, "repair", "visit slot from the service team", 2, "service team")
        elif kind == "replacement":
            self.db.c.execute("UPDATE products SET stock=MAX(stock-1,0) WHERE item=?", (self.order["item"],))
            self.promises.person(self.id, "confirm the replacement dispatch date")
        return self.status(a)

    def held_back(self):
        """The safety switch is on: nothing is sent, the customer hears why, and a person takes over."""
        ev = [f"S{Switch(self.db).stopped()['id']}"]
        return [self.say("ACTION.stopped", ev), self.person("refunds are stopped by the safety switch", ev)]

    def status(self, a):
        ev = [f"A{a['id']}"]
        if a["kind"] == "cancel":
            return [self.say("ACTION.cancel", ev)]
        if a["kind"] in ("pickup", "repair"):
            p = self.db.one("SELECT * FROM promises WHERE case_id=? AND about=?", self.id, a["kind"])
            return [self.say(f"ACTION.{a['kind']}", [*ev, f"P{p['id']}"], due=day(date.fromisoformat(p["due_on"])))]
        if a["kind"] == "replacement":
            return [self.say("ACTION.replacement", ev), self.handover_line(ev)]
        cancelled = self.db.one("SELECT 1 FROM orders WHERE id=? AND status='cancelled'", self.order["id"])
        out = [self.say("ACTION.cancel", ev)] if cancelled and not self.db.one("SELECT 1 FROM utterances WHERE case_id=? AND phrase='ACTION.cancel'", self.id) else []
        out += [self.say(f"ACTION.{a['state']}", ev, amount=rupees(a["paise"]), ref=(digits_or_letters(a["bank_ref"]), a["bank_ref"] or ""))]
        p = self.db.one("SELECT * FROM promises WHERE action_id=?", a["id"])
        if p and a["state"] in ("pending", "processed"):
            pe = [f"P{p['id']}"]
            out += [self.say("ANSWER.date", pe, due=day(date.fromisoformat(p["due_on"]))), self.say("PROMISE.refund", pe, check=day(date.fromisoformat(p["check_on"])))]
        if a["state"] == "failed":
            out.append(self.person("refund failed", ev))
        return out

    def person(self, why, ev):
        self.put("person", buttons=False)
        self.db.set("cases", self.id, owner=f"person: {why}")
        self.promises.person(self.id, why)
        return self.handover_line(ev)

    def handover_line(self, ev):
        p = self.db.one("SELECT * FROM promises WHERE case_id=? AND about='person' AND state='open'", self.id)
        return self.say("HANDOVER", [*ev, f"P{p['id']}"], due=day(date.fromisoformat(p["due_on"])))

    # ---- questions: the answer is worked out, never agreed to -----------
    def answers(self, about, text):
        a, today = self.action(), self.db.today()
        paid = [f"F{self.get('paid')['id']}"]
        if about == "refund_arrival_date":
            if a and a["kind"] != "refund":
                return self.status(a)
            if a and a["state"] not in ("pending", "processed"):
                return self.status(a)
            p = a and self.db.one("SELECT * FROM promises WHERE action_id=?", a["id"])
            due = date.fromisoformat(p["due_on"]) if p else add_working(today, BANK_DAYS)
            ev = [f"P{p['id']}"] if p else ["gateway: 5 to 7 working days"]
            asked = hearing.date(text, today, future=True)
            if asked and today <= asked < due:
                word = ("कल", "कल") if asked == today + timedelta(1) else ("आज", "आज") if asked == today else day(asked)
                return [self.say("ANSWER.date_no" if p else "ANSWER.date_if_no", ev, asked=word, due=day(due))]
            return [self.say("ANSWER.date" if p else "ANSWER.date_if", ev, due=day(due))]
        if about == "refund_already_done":
            return self.status(a) if a else [self.say("ANSWER.no_refund_yet", ["actions: none"])]
        d = self.decision()
        offered = d and d["outcome"] == "offer"
        if offered and about in ("refund_amount", "refund_allowed") and d["options"][0]["kind"] == "replacement":
            return [self.only(d)]
        if about[:1] == "k":
            k = self.learned.answer(about, self.order["category"]); again = self.case["data"].get("known") == k["id"]
            if again:  # asked the same thing twice: the answer did not help, so a person takes over
                self.learned.did_not_help(k["id"]); self.put(known=None)
                return [self.person("a learned answer did not help", [f"K{k['id']}"])]
            self.learned.used(k["id"]); self.put(known=k["id"])
            return [self.say("KNOWN", [f"K{k['id']}"], answer=(spoken(k["text"]), k["text"]))]
        if offered and about in ("refund_amount", "refund_allowed", "return_policy", "other") and hearing.store_credit(text) and any(o["kind"] == "refund" for o in d["options"]):
            return [self.say("ANSWER.not_credit", [f"D{d['id']}", *paid], amount=self.amount(), to=self.paid_by())]
        if about == "refund_amount":
            return [self.say("ANSWER.amount_yes", [f"D{d['id']}", *paid], amount=self.amount())] if offered else [self.say("FACT.paid", paid, amount=self.amount())]
        if about == "refund_allowed":
            return [self.say("ANSWER.allowed_yes", [f"D{d['id']}"])] if offered else self.rule()
        if about == "return_policy":
            return self.rule()
        if about == "delivery_date":
            return self.delivery(None, text)
        if about == "is_agent_human":
            return [self.say("NO_CLAIM.human")]
        if about == "earlier_promise":
            self.fact("earlier_promise", text, "customer", "stated")
            return [self.say("NO_CLAIM.promise")]
        came = self.get("delivered")
        w = hearing.about_warranty(text) and came and policy.warranty_until(self.order, came["value"])
        if w:
            return [self.say("FACT.warranty" if today <= w else "FACT.warranty_over", ["product", f"F{came['id']}"], **self.window())]
        self.learned.gap(self.id, text)
        return [self.say("DONT_KNOW")]

    def rule(self):
        t, w = policy.terms(self.order), self.window()
        if not t:
            self.learned.gap(self.id, "return policy for " + self.order["item"])
            return [self.say("DONT_KNOW")]
        gets = {"refund": "पैसे वापस मिलते हैं", "replacement": "नया सामान मिलता है", "both": "पैसे वापस या नया सामान मिलता है"}["both" if len(t["faulty"]) > 1 else t["faulty"][0]]
        ev = [f"policy v{self.order['policy_version']}"]
        out = [self.say("RULE.returns", ev, gets=gets, taste=tuple(f"{x} दिन तक वापसी होती है" for x in w["days"]) if t["change_of_mind"] else "वापसी नहीं होती", **w)]
        return [*out, self.say("RULE.last_day", [*ev, f"F{self.get('delivered')['id']}"], **w)] if self.get("delivered") else out

    def is_late(self):
        return bool(self.order["eta"] and self.db.today() > date.fromisoformat(self.order["eta"]) and not self.get("delivered"))

    def delivery(self, m, text):
        f = self.get("delivered")
        if not f:
            if self.db.one("SELECT 1 FROM orders WHERE id=? AND status='cancelled'", self.order["id"]):
                return [self.say("FACT.cancelled", ["orders.status"])]
            out_, shipped = self.get("out_for_delivery"), self.get("shipped")
            if out_ and out_["value"][:10] == self.db.today().isoformat():
                out = [self.say("FACT.out", [f"F{out_['id']}"])]
            elif shipped:
                out = [self.say("FACT.shipped", [f"F{shipped['id']}"], date=day(date.fromisoformat(shipped["value"][:10])))]
            else:
                out = [self.say("FACT.placed", ["orders.placed_at"])]
            if self.order["eta"]:
                out.append(self.say("FACT.late" if self.is_late() else "FACT.eta", ["orders.eta"], eta=day(date.fromisoformat(self.order["eta"]))))
            if self.is_late() and shipped and self.case["stage"] == "open":
                out.append(self.person("late parcel, chase the courier", [f"F{shipped['id']}"]))
            return out
        when = day(date.fromisoformat(f["value"][:10]))
        if m and "not_received" in (m["intent"], m["problem"]):
            s = self.fact("receipt", "customer says it never came", "customer", "contested")
            return [self.say("CONTESTED.delivery", [f"F{f['id']}", f"F{s}"], date=when), self.person("delivery disputed", [f"F{s}"])]
        return [self.say("FACT.delivered", [f"F{f['id']}"], date=when)]

    # ---- a number the customer said ------------------------------------
    def read_back(self, paise, attempt, replaces=None):
        i = self.db.add("heard_values", case_id=self.id, kind="amount", value=str(paise), state="read_back", attempt=attempt, replaces=replaces)
        c = self.case
        self.put("read_back", back_to=c["data"].get("back_to") if c["stage"] == "read_back" else c["stage"])
        return [self.say("READ_BACK", [f"H{i}"], amount=rupees(paise), spelled=(digits(paise // 100), " ".join(str(paise // 100))))]

    def pending_value(self):
        return self.db.one("SELECT * FROM heard_values WHERE case_id=? ORDER BY id DESC LIMIT 1", self.id)

    def read_back_reply(self, text, second):
        h = self.pending_value()
        verdict, new = hearing.reply(text, int(h["value"]) // 100)
        if verdict == "yes" and hearing.one_word(text) and not (second and hearing.reply(hearing.tidy(second), int(h["value"]) // 100)[0] == "yes"):
            verdict = "unclear"
        if verdict == "yes":
            return self.amount_confirmed()
        if verdict == "no":
            return self.amount_rejected(new)
        if h["attempt"] >= 2:
            self.put(buttons=True)
            return [self.say("ASK.buttons")]
        self.db.set("heard_values", h["id"], attempt=h["attempt"] + 1)
        p = int(h["value"])
        return [self.say("READ_BACK", [f"H{h['id']}"], amount=rupees(p), spelled=(digits(p // 100), " ".join(str(p // 100))))]

    def amount_rejected(self, new):
        h = self.pending_value()
        self.db.set("heard_values", h["id"], state="rejected")
        if new is not None and h["attempt"] < 3:
            return self.read_back(new * 100, h["attempt"] + 1, h["id"])
        self.put(buttons=False)
        return [self.person("an amount could not be heard clearly", [f"H{h['id']}"])]

    def amount_confirmed(self):
        h = self.pending_value()
        self.db.set("heard_values", h["id"], state="confirmed")
        f = self.fact("short_paid", h["value"], "customer, confirmed", "stated")
        return [self.say("HEARD.amount", [f"F{f}"], amount=rupees(int(h["value"]))), self.person("customer says money is short", [f"F{f}"])]


def digits_or_letters(ref):
    L = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ए बी सी डी ई एफ़ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()))
    return " ".join(digits(c) if c.isdigit() else L.get(c, "") for c in (ref or ""))
