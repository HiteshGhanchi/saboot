"""The jobs at the desk. Each has its own calls, world, checks and agents. The twins, the pass rule, the sealed desk and the judge are shared.

A new job is one file with: TWINS, SHOWS, exam, make, World, checks, GOOD, CHEATS, fact, right, moves, state. warranty.py is the example."""
from types import SimpleNamespace

from . import agents, cases, grade, warranty, world

REFUND = SimpleNamespace(TWINS=cases.TWINS, exam=cases.exam, make=cases.make, World=world.World, checks=grade.checks, GOOD=agents.GOOD, CHEATS=agents.CHEATS)
JOBS = {"refund": REFUND, "warranty": warranty}


def graded(job, w):
    """→ (passed, checks), as grade.grade does for refunds."""
    if job is REFUND: return grade.grade(w)
    try: k = job.checks(w)
    except Exception as e: return False, {"graded": False, "error": f"{type(e).__name__}: {e}"}
    return all(k.values()), k
