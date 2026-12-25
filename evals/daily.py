"""One command a day until everything is done: .venv\\Scripts\\python evals/daily.py

1. the test calls with the real model, 2. the comparison with the free-speaking model, 3. fresh result pages.
Each part continues where the daily model limit stopped it, and nothing finished is asked again."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def go(python, *args):
    print("\n==", " ".join(args), flush=True)
    return subprocess.run([str(python), "-B", "-W", "ignore", *(str(ROOT / "evals" / args[0]), *args[1:])], cwd=ROOT).returncode


go(sys.executable, "run.py")
go(sys.executable, "run.py", "live")
go(sys.executable, "compare.py")
kit = next((p for p in (ROOT / ".venv-evals/Scripts/python.exe", ROOT / ".venv-evals/bin/python") if p.exists()), None)
if kit: go(kit, "score.py")
else: print("Set up .venv-evals to update evals/RESULTS.md (README, Tracing and evals).")
