"""Plays the test calls through the real server code and saves every reply with the records behind it.

  .venv\\Scripts\\python evals/run.py                 the model's answers are taken from the labels: tests our code, free
  .venv\\Scripts\\python evals/run.py live [ids...]    the real model answers: tests the whole agent

Live results are saved after every call, so when a daily limit stops the run, the same command continues later.
Calls that came out wrong are played again, so run it once more after a fix."""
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

from play import A, DailyLimit, Player, play

A.mind = Player()
right = lambda c, r: r["stage"] == c["expect"]["stage"] and r["action"] == c["expect"]["action"]
f = OUT / f"calls_{name}.jsonl"
done = {json.loads(x)["id"]: json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()} if live and f.exists() else {}
cases = [json.loads(x) for x in (ROOT / "evals/data/calls.jsonl").read_text(encoding="utf-8").splitlines()]
if not live: Path(os.environ["SABOOT_TRACE_FILE"]).unlink(missing_ok=True)
with TestClient(A.app, raise_server_exceptions=True) as w:
    print("traces go to:", A.trace.where)
    for case in cases:
        if case["id"] not in only and (only or case["id"] in done and right(case, done[case["id"]])): continue  # calls that went wrong are tried again
        try: done[case["id"]] = play(w, case, live)
        except DailyLimit:
            print("Daily model limit reached. Run the same command later to continue."); break
        r = done[case["id"]]; print(("ok  " if right(case, r) else "MISS"), case["id"], r["stage"], r["action"], flush=True)
        f.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in done.values()), encoding="utf-8", newline="\n")
print(len(done), "of", len(cases), "calls saved in", f.relative_to(ROOT))
