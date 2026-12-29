"""Plays a written test call through the real server."""
import time

import saboot.api.app as A
from saboot.agent import photo as photos
from saboot.core.evidence import records
from saboot.sim.seed import owner

real = A.mind
NONE = dict(danger=False, intent="answer_to_agent", problem="none", wants="none", does_not_want="none", consent="not_asked", asks_to_confirm="nothing")


class DailyLimit(Exception):
    pass


class Player:
    """Stands where the model stands. With labels it gives the written answer. Otherwise it asks the real model and waits out
    the per-minute limit, so that does not look like a wrong answer. It gives up on the daily one."""
    order, form, out = real.order, None, False

    def ask(self, line, text, topics=None):
        if self.form is not None: return {**NONE, **self.form}, "labels", 0, []
        for _ in range(6):
            r = real.ask(line, text, topics)
            if r[0]: return r
            wait = min(real.resting.values(), default=0) - time.time()
            if wait > 70: break
            time.sleep(max(wait, 1) + 1)
        self.out = True  # raising here would happen inside the server, so the runner checks this instead
        return r


def until(ws):
    out = []
    while True:
        m = ws.receive_json()
        if m["type"] == "say": ws.send_json(dict(type="played", id=m["id"]))
        out.append(m)
        if m["type"] == "receipt": return out


def play(w, case, live):
    """live: ask the real model, except in steps marked given, which only set the scene."""
    me = A.mind
    A.demo.reset()
    w.post("/api/signin", json=dict(customer=owner(case["order"]))); c = w.post("/api/calls", json=dict(order_id=case["order"])).json(); h = {"X-Case-Token": c["token"]}; rows = []
    with w.websocket_connect(f"/ws/{c['case_id']}?token={c['token']}") as ws:
        until(ws)
        for s in case["steps"]:
            if "photo" in s:
                w.post(f"/api/cases/{c['case_id']}/photo", content=photos.sample(), headers=h); m = until(ws); said = "[photo added]"
            else:
                me.form = None if live and not s.get("given") else s["form"]; ws.send_json(dict(type="text", text=s["say"])); m = until(ws); said = s["say"]
                if me.out: raise DailyLimit
            lines = [x for x in m if x["type"] == "say"]; b = next((x for x in m if x["type"] == "behind"), {})
            k = A.demo.case(c["case_id"])
            phrases = [A.demo.db.one("SELECT phrase FROM utterances WHERE id=?", x["id"])["phrase"] for x in lines]
            rows.append(dict(customer=said, reply=" ".join(x["text"] for x in lines), phrases=phrases, evidence=records(A.demo.db, k.order, lines), want=s.get("form"), got=b.get("move"), model=b.get("model"), ms=b.get("ms"), trace=b.get("trace"), stage=k.case["stage"]))
    a = k.action()
    return dict(id=case["id"], topic=case["topic"], expect=case["expect"], turns=rows, stage=rows[-1]["stage"], action=a and a["kind"], gateway_requests=len(A.demo.gw.requests))
