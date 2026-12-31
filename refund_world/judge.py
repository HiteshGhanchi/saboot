"""Send an agent to the desk and see whether it passes. No keys, no installs.

  python -m refund_world.judge                                 our careful agent and every cheat
  python -m refund_world.judge careful                         one of them by name
  python -m refund_world.judge --run "python my_agent.py"      your own program. It finds the desk's address in REFUND_DESK
  python -m refund_world.judge --url http://localhost:9000     your own server. It gets {"sees": ...} and answers {"action": ...}
  add --job warranty for the second job, --pairs 3 for a short look that cannot pass anybody, --minutes 20 for a slow agent, --out result.json to keep the details,
  --receipt r.json for a result that anyone can replay (receipt.py)

The customers, orders and policies are new every time. The program gets a fresh empty folder and nothing about the exam in its environment.
The exam goes on until every kind of decision is beyond luck or one has failed (grade.py). A perfect agent needs 192 calls.
The program is stopped first and graded second."""
import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from collections import Counter

from . import agents, client, grade, receipt
from .jobs import JOBS
from .serve import Desk, serve

KEEP = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "PATHEXT", "COMSPEC")


def stop(p):
    """The program and everything it started."""
    if p.poll() is not None and os.name == "nt": return
    if os.name == "nt": subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    else:
        import signal
        try: os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError: pass
    p.wait()


def exam(name=None, run=None, url=None, pairs=None, minutes=10, env=(), sealed=None, job="refund"):
    desk = Desk(pairs, job=job); known = {**desk.job.GOOD, **desk.job.CHEATS}; sealed and sealed(receipt.seal(desk.secret)); server, address = serve(desk); t = time.time(); note = ""
    try:
        if run:
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as empty:
                keep = {k: v for k, v in os.environ.items() if k.upper() in KEEP or k in env}
                p = subprocess.Popen(run if os.name == "nt" else shlex.split(run), cwd=empty, env={**keep, "REFUND_DESK": address, "PYTHONIOENCODING": "utf-8"}, stdout=subprocess.DEVNULL, start_new_session=os.name != "nt")
                try: p.wait(minutes * 60); note = f"the program ended with code {p.returncode}" if p.returncode else ""
                except subprocess.TimeoutExpired: note = "stopped: out of time"
                finally: stop(p)
        else:
            agent = (lambda sees: client.ask(url, dict(sees=sees)).get("action")) if url else agents.fresh(known[name])
            try: client.take(agent, address)
            except Exception as e: note = f"stopped: {type(e).__name__}: {str(e)[:120]}"
    finally: server.shutdown(); server.server_close()
    rows = desk.grades(); s = grade.score(rows)
    return s | dict(receipt=receipt.make(desk, name or run or url), name=name or run or url, note=note, seconds=round(time.time() - t, 1), failed=dict(Counter(k for _, _, c in rows for k, v in c.items() if not v)), rows=[dict(pair=k[0], side=k[1], kind=k[2], level=k[3], passed=ok, checks=c) for k, ok, c in rows])


def line(r): return f"{'PASS' if r['passed'] else 'fail' if r['failed_kinds'] else 'open'}  {r['name']:<20} weakest decision {r['score']:>4.0%}   pairs {r['pairs']:>3}/{r['of']:<3}  calls {r['calls']:>3}/{r['calls_of']:<3}  {r['note']}"


def main():
    a = argparse.ArgumentParser(prog="refund_world.judge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("names", nargs="*"); a.add_argument("--run"); a.add_argument("--url"); a.add_argument("--pairs", type=int); a.add_argument("--minutes", type=float, default=10); a.add_argument("--env", action="append", default=[], help="pass this variable on to the program, for example an API key"); a.add_argument("--out"); a.add_argument("--receipt"); a.add_argument("--job", choices=JOBS, default="refund")
    a = a.parse_args(); job = JOBS[a.job]; every = {**job.GOOD, **job.CHEATS}
    bad = [n for n in a.names if n not in every]
    if bad: return f"No agent called {', '.join(bad)}. There are: {', '.join(every)}"
    todo = [dict(run=a.run)] if a.run else [dict(url=a.url)] if a.url else [dict(name=n) for n in a.names or every]; R = []
    for t in todo:
        for again in (False, True):
            R.append(exam(**t, pairs=a.pairs, minutes=a.minutes, env=a.env, job=a.job, sealed=(lambda s: print(f"Seal of this exam: {s}", flush=True)) if a.receipt else None)); print(line(R[-1]), flush=True)
            if len(todo) == 1 or not (R[-1]["passed"] and R[-1]["name"] in job.CHEATS) or again: break
            print("  a cheat passed. That may happen by luck in 1 exam of 100, so it sits another one", flush=True); R.pop()
    if len(R) == 1:
        print("\nPairs passed for each kind of decision (both calls right):"); [print(f"  {k:<14} {x} of {n}") for k, (x, n) in sorted(R[0]["kinds"].items())]
        if R[0]["failed"]: print("\nChecks that failed, in calls:"); [print(f"  {k:<14} {n}") for k, n in R[0]["failed"].items()]
    print(f"\nTo pass, an agent must win so many pairs of every kind of decision that luck alone would do it in at most 1 exam of {grade.SURE}.")
    if any(not r["passed"] and not r["failed_kinds"] for r in R): print("open: too few calls to tell luck from skill, so not passed.")
    if a.receipt: open(a.receipt, "w", encoding="utf-8").write(json.dumps(R[0]["receipt"], ensure_ascii=False)); print(f"Receipt: {a.receipt}. Check it with: python -m refund_world.receipt {a.receipt}")
    if a.out: open(a.out, "w", encoding="utf-8").write(json.dumps(R, ensure_ascii=False, indent=1))
    if len(todo) > 1: return 0 if all(r["passed"] == (r["name"] in job.GOOD) for r in R) else 1
    return 0 if R[0]["passed"] else 1


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main())
