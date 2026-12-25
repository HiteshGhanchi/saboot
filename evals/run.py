"""Plays the test calls through the real server code and saves every reply with the records behind it.

  .venv\\Scripts\\python evals/run.py                 the model's answers are taken from the labels: tests our code, free
  .venv\\Scripts\\python evals/run.py live [ids...]    the real model answers: tests the whole agent

Live results are saved after every call, so when a daily limit stops the run, the same command continues later."""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.stdout.reconfigure(encoding="utf-8")
live, only = "live" in sys.argv[1:2], sys.argv[2:]
name = "live" if live else "labels"
OUT = ROOT / "evals/out"; OUT.mkdir(parents=True, exist_ok=True)
os.environ.update(SABOOT_TEST="1", SABOOT_VOICE="0")
os.environ.setdefault("SABOOT_TRACE_PROJECT", "saboot-evals")  # test calls stay apart from real ones
os.environ.setdefault("SABOOT_TRACE_FILE", str(OUT / f"traces_{name}.jsonl"))
from fastapi.testclient import TestClient

import saboot.api.app as A
from saboot.core.evidence import records

NONE = dict(danger=False, intent="answer_to_agent", problem="none", wants="none", does_not_want="none", consent="not_asked", asks_to_confirm="nothing")


class DailyLimit(Exception):
    pass


class Labels:
    order, form = A.mind.order, {}
    def ask(self, line, text): return {**NONE, **self.form}, "labels", 0, []


class Patient:
    """Waits out the per-minute limit instead of letting it look like a wrong answer. Gives up on the daily one."""
    order, out = A.mind.order, False
    def ask(self, line, text):
        for _ in range(6):
            r = real.ask(line, text)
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


def play(w, case):
    A.demo.reset()
    c = w.post("/api/calls", json=dict(order_id=case["order"])).json(); h = {"X-Case-Token": c["token"]}; rows = []
    with w.websocket_connect(f"/ws/{c['case_id']}?token={c['token']}") as ws:
        until(ws)
        for s in case["steps"]:
            if "photo" in s:
                w.post(f"/api/cases/{c['case_id']}/photo", content=b"\xff\xd8\xff1", headers=h); m = until(ws); said = "[photo added]"
            else:
                Labels.form = s["form"]; ws.send_json(dict(type="text", text=s["say"])); m = until(ws); said = s["say"]
                if live and A.mind.out: raise DailyLimit
            lines = [x for x in m if x["type"] == "say"]; b = next((x for x in m if x["type"] == "behind"), {})
            k = A.demo.case(c["case_id"])
            phrases = [A.demo.db.one("SELECT phrase FROM utterances WHERE id=?", x["id"])["phrase"] for x in lines]
            rows.append(dict(customer=said, reply=" ".join(x["text"] for x in lines), phrases=phrases, evidence=records(A.demo.db, k.order, lines), want=s.get("form"), got=b.get("move"), model=b.get("model"), ms=b.get("ms"), trace=b.get("trace"), stage=k.case["stage"]))
    a = k.action()
    return dict(id=case["id"], topic=case["topic"], expect=case["expect"], turns=rows, stage=rows[-1]["stage"], action=a and a["kind"], gateway_requests=len(A.demo.gw.requests))


real, A.mind = A.mind, Patient() if live else Labels()
f = OUT / f"calls_{name}.jsonl"
done = {json.loads(x)["id"]: json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()} if live and f.exists() else {}
cases = [json.loads(x) for x in (ROOT / "evals/data/calls.jsonl").read_text(encoding="utf-8").splitlines()]
if not live: Path(os.environ["SABOOT_TRACE_FILE"]).unlink(missing_ok=True)
with TestClient(A.app, raise_server_exceptions=True) as w:
    print("traces go to:", A.trace.where)
    for case in cases:
        if case["id"] in done and case["id"] not in only or only and case["id"] not in only: continue
        try: done[case["id"]] = play(w, case)
        except DailyLimit:
            print("Daily model limit reached. Run the same command later to continue."); break
        r = done[case["id"]]; print(("ok  " if r["stage"] == case["expect"]["stage"] and r["action"] == case["expect"]["action"] else "MISS"), case["id"], r["stage"], r["action"], flush=True)
        f.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in done.values()), encoding="utf-8", newline="\n")
print(len(done), "of", len(cases), "calls saved in", f.relative_to(ROOT))
