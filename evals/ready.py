"""Run this once the Future AGI keys are set:

  .venv\\Scripts\\python evals/ready.py

1. checks the keys, 2. replays the 20 test calls so their traces appear in Future AGI, 3. runs the hosted evals and writes evals/RESULTS.md."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
from saboot.agent.mind_keys import secret

NAMES = ("FI_API_KEY", "FI_SECRET_KEY")


def main():
    for n in NAMES:
        if not secret(n): return f"{n} is not set. See docs/TODO.md, step 1."
        os.environ[n] = secret(n).strip()
    from fi_instrumentation.auto._cli import check_collector
    from fi_instrumentation.auto._config import resolve
    ok, why = check_collector(resolve(), timeout=15); print("1. Keys:", why)
    if not ok: return "Future AGI did not accept the keys. Nothing else was run."
    print("2. Replaying the test calls. Their traces go to the project saboot-evals")
    if subprocess.run([sys.executable, "-B", str(ROOT / "evals/run.py")], cwd=ROOT).returncode: return "The test calls did not finish."
    kit = next((p for p in (ROOT / ".venv-evals/Scripts/python.exe", ROOT / ".venv-evals/bin/python") if p.exists()), None)
    if not kit: return "Traces are sent. For the evals, set up .venv-evals first (README, Tracing and evals)."
    print("3. Hosted evals, a few minutes. Each new one uses 1 credit")
    if subprocess.run([str(kit), "-W", "ignore", str(ROOT / "evals/score.py"), "--hosted"], cwd=ROOT).returncode: return "The evals did not finish. Run this again, finished ones are kept."


if __name__ == "__main__": sys.exit(main())
