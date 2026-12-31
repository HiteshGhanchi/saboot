"""Money moves at most once. The action is saved before the request is sent, and nothing is re-sent until the gateway says it has never seen it."""
from .dates import add_working
from .switch import Switch

NEXT = {"saved": {"sent"}, "sent": {"pending", "unknown", "processed", "failed"}, "unknown": {"pending", "processed", "saved", "failed"},
        "pending": {"processed", "referenced", "failed"}, "processed": {"referenced", "confirmed", "failed"},
        "referenced": {"confirmed", "failed"}, "confirmed": set(), "failed": set()}
BANK_DAYS = 7  # the gateway says 5 to 7 working days; we promise the later one


class GatewayTimeout(Exception):
    pass


class Refunds:
    def __init__(self, db, gateway):
        self.db, self.gw = db, gateway

    def move(self, action_id, state, **kw):
        a = self.db.one("SELECT * FROM actions WHERE id=?", action_id)
        if state not in NEXT[a["state"]]:
            return False
        self.db.set("actions", action_id, state=state, updated_at=self.db.now(), **kw)
        return True

    def left_to_refund(self, order_id):
        o = self.db.one("SELECT paise FROM orders WHERE id=?", order_id)
        used = self.db.one("SELECT COALESCE(SUM(paise),0) s FROM actions WHERE order_id=? AND kind='refund' AND state!='failed'", order_id)
        return o["paise"] - used["s"]

    def start(self, case, decision, consent_id, option):
        """Save first. Returns the action, or None if this money has already been claimed."""
        key = f"{case['order_id']}:{decision['id']}:{option['kind']}"
        with self.db.tx():
            old = self.db.one("SELECT * FROM actions WHERE idempotency_key=?", key)
            if old:
                return old
            live = self.db.one("SELECT 1 FROM actions WHERE order_id=? AND state!='failed' AND NOT (kind='pickup' AND state='confirmed')", case["order_id"])
            if live or (option["kind"] == "refund" and self.left_to_refund(case["order_id"]) < option["paise"]):
                return None
            i = self.db.add("actions", case_id=case["id"], order_id=case["order_id"], decision_id=decision["id"], consent_id=consent_id, kind=option["kind"],
                            paise=option.get("paise", 0), state="saved", idempotency_key=key, updated_at=self.db.now())
        return self.db.one("SELECT * FROM actions WHERE id=?", i)

    def send(self, action_id):
        """saved → sent → whatever the gateway says. Only the caller that moves saved to sent makes the request.
        Every refund leaves through here, retries too, so this is where the safety switch is checked."""
        with self.db.tx():
            if Switch(self.db).stopped() or not self.move(action_id, "sent"):
                return
        a = self.db.one("SELECT * FROM actions WHERE id=?", action_id)
        try:
            r = self.gw.refund(a["idempotency_key"], a["paise"])
        except GatewayTimeout:
            self.move(action_id, "unknown")
            return
        self.move(action_id, r["state"], gateway_ref=r.get("ref"))

    def reconcile(self):
        """After a crash or a timeout: ask first, send again only if the gateway has never seen the key."""
        for a in self.db.all("SELECT * FROM actions WHERE kind='refund' AND state IN ('saved','sent','unknown')"):
            try:
                r = self.gw.lookup(a["idempotency_key"])
            except GatewayTimeout:
                continue
            if a["state"] == "sent":
                self.move(a["id"], "unknown")
            if r:
                if a["state"] == "saved":
                    self.move(a["id"], "sent")
                self.move(a["id"], r["state"], gateway_ref=r.get("ref"))
            else:
                self.move(a["id"], "saved")
                self.send(a["id"])

    def event(self, e):
        """A gateway event may arrive twice, late or in the wrong order."""
        with self.db.tx():
            if self.db.one("SELECT 1 FROM gateway_events WHERE event_id=?", e["event_id"]):
                return "duplicate"
            self.db.add("gateway_events", event_id=e["event_id"], payload=e, at=self.db.now())
            a = self.db.one("SELECT * FROM actions WHERE idempotency_key=?", e["key"])
            if not a:
                return "no such refund"
            if e.get("paise", a["paise"]) != a["paise"]:
                self.db.set("cases", a["case_id"], owner="person: gateway amount differs")
                return "amount differs"
            if not self.move(a["id"], e["state"], **({"bank_ref": e["bank_ref"]} if e.get("bank_ref") else {})):
                return "ignored"
            if e["state"] == "failed":
                self.db.set("cases", a["case_id"], owner="person: refund failed", stage="person")
                self.db.c.execute("UPDATE promises SET state='missed' WHERE action_id=? AND state='open'", (a["id"],))
            return "applied"


class Promises:
    """Every date we say becomes a row with an owner, and we check it before the customer has to."""

    def __init__(self, db):
        self.db = db

    def refund(self, action):
        old = self.db.one("SELECT * FROM promises WHERE action_id=?", action["id"])
        if old:
            return old
        due = add_working(self.db.today(), BANK_DAYS)
        i = self.db.add("promises", case_id=action["case_id"], action_id=action["id"], about="refund", due_on=due.isoformat(), check_on=add_working(due, -2).isoformat(),
                        basis="gateway: 5 to 7 working days", state="open", owner="agent")
        return self.db.one("SELECT * FROM promises WHERE id=?", i)

    def other(self, case_id, about, basis, days, owner):
        due = add_working(self.db.today(), days).isoformat()
        i = self.db.add("promises", case_id=case_id, about=about, due_on=due, check_on=due, basis=basis, state="open", owner=owner)
        return self.db.one("SELECT * FROM promises WHERE id=?", i)

    def person(self, case_id, about):
        old = self.db.one("SELECT * FROM promises WHERE case_id=? AND about='person' AND state='open'", case_id)
        if old:
            return old
        due = add_working(self.db.today(), 1)
        i = self.db.add("promises", case_id=case_id, about="person", due_on=due.isoformat(), check_on=due.isoformat(), basis=about, state="open", owner="support team")
        return self.db.one("SELECT * FROM promises WHERE id=?", i)

    def tick(self):
        """Run every morning. Tells the customer first, and never counts silence as success."""
        today, sent = self.db.today().isoformat(), []

        def say(p, kind, text):
            if not self.db.one("SELECT 1 FROM messages WHERE promise_id=? AND text=?", p["id"], text):
                self.db.add("messages", case_id=p["case_id"], promise_id=p["id"], text=text, at=self.db.now())
                sent.append(kind)

        for p in self.db.all("SELECT * FROM promises WHERE state IN ('open','asked','late')"):
            if p["about"] != "refund":
                if today > p["due_on"]:
                    self.db.set("promises", p["id"], state="missed", owner="support lead")
                continue
            a = self.db.one("SELECT * FROM actions WHERE id=?", p["action_id"])
            if a["state"] == "failed":
                continue
            if a["bank_ref"] and today >= p["check_on"]:
                say(p, "reference", f"Aapke refund ka bank reference number {a['bank_ref']} hai. Bank ko yeh number dikha sakte hain.")
            elif p["check_on"] <= today < p["due_on"] and p["state"] == "open":
                self.db.set("promises", p["id"], state="late", owner="support team")
                say(p, "late", "Aapka refund abhi bank tak pahunchne ka proof nahi mila. Humne apni support team ko bata diya hai.")
            if today >= p["due_on"] and p["state"] != "asked":
                self.db.set("promises", p["id"], state="asked")
                say(p, "ask", "Kya refund ka paisa aapke account mein aa gaya?")
        return sent

    def answer(self, promise_id, arrived, refunds):
        p = self.db.one("SELECT * FROM promises WHERE id=?", promise_id)
        if arrived:
            if not refunds.move(p["action_id"], "confirmed"):
                return False
            self.db.set("promises", p["id"], state="kept")
            self.db.set("cases", p["case_id"], stage="closed")
        else:
            self.db.set("promises", p["id"], state="missed", owner="support lead")
            self.db.set("cases", p["case_id"], stage="person", owner="support lead")
            self.person(p["case_id"], "refund did not arrive by the promised date")
        return True


