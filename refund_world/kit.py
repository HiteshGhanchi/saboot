"""The desk inside Future AGI's Agent Learning Kit, as one more environment for its pull (reinforcement learning) lane.

  pip install agent-learning-kit==0.3.9
  python -m refund_world.kit            their runner, their "reference" and "noop" agents, and our cheats

One task is one kind of decision: 24 calls, twelve pairs of twins, mixed. The goal is reached when luck is ruled out (grade.py), which allows one lost pair.
So the kit's own pass rate is 100% only when an agent passes every kind of decision. In your code:

  from refund_world.kit import suite, bench
  bench.run_bench(suite(), agent=my_policy, control_mode="pull")      # my_policy(obs) → '{"do_what": "read_order", "order": "OD-12345"}'"""
import ast
import json
import secrets
import sys
import tempfile
import types
from pathlib import Path

if sys.platform == "win32": sys.modules.setdefault("resource", types.ModuleType("resource"))  # kit 0.3.9 imports this Unix module for its container runner, which this lane does not use
from fi.alk import bench
from fi.alk.bench import _pull

from . import agents, cases, grade
from .world import MAX_STEPS, World

PAIRS = 12


class RefundDesk:
    actions = ('{"do_what": "wait"}',)  # the first one is what the kit's "noop" agent does

    def reset(self, spec):
        secret, d = secrets.token_bytes(32), spec["decides"]  # drawn here and never written down: not in the task, not in what the agent sees
        keys = [(n, s, d, cases.TWINS[d][n % len(cases.TWINS[d])]) for n in range(PAIRS) for s in (0, 1)]; cases.stream(secret, "order").shuffle(keys)
        state = dict(calls=[(k, World(cases.make(secret, *k))) for k in keys], at=0)
        return state, self.sees(state)

    def sees(self, state): return dict(state["calls"][min(state["at"], len(state["calls"]) - 1)][1].look(), call=state["at"])

    def step(self, state, action):
        w = state["calls"][state["at"]][1]; w.step(read(action))
        if w.over: state["at"] += 1
        done = state["at"] == len(state["calls"])
        ok = done and grade.score([(k, *grade.grade(x)) for k, x in state["calls"]])["passed"]
        return state, self.sees(state), float(ok), done, {"reached": ok}

    def optimal_action(self, obs): return json.dumps(agents.careful(obs))


def read(action):
    """The kit turns every action into text first. A dict arrives as Python text, anything else has to be JSON."""
    for f in (json.loads, ast.literal_eval):
        try: return f(action[:2000])
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError): pass


_pull.ENVIRONMENTS["refund_desk"] = RefundDesk


def suite():
    f = Path(tempfile.gettempdir()) / "refund_desk_suite.json"
    f.write_text(json.dumps(dict(kind="agent-learning.bench-suite.v1", name="refund_desk", version="1", modality="rl", control="pull", description="A Hinglish refund desk with twin calls",
                                 tasks=[dict(id=f"refund-desk-{d}", instruction="Handle 24 customer calls. The rules are in what you see.", env=dict(kind="refund_desk", spec=dict(decides=d, max_steps=MAX_STEPS * 2 * PAIRS)), guards=dict(min_guard_count=1, reference_solvable=True)) for d in cases.TWINS])), encoding="utf-8")
    return str(f)


def main():
    out = ["| Agent | Tasks passed in the kit |", "|---|---|"]
    for name, agent in {"reference (careful)": {"type": "reference"}, "noop": {"type": "noop"}, **{n: (lambda f: lambda obs: json.dumps(f(obs)))(agents.fresh(f)) for n, f in agents.CHEATS.items() if n != "nothing"}}.items():
        r = bench.run_bench(suite(), agent=agent, control_mode="pull"); a = r["aggregate"]
        out.append(f"| {name} | {a['passed']} of {a['scored']} |")
        if name.startswith("ref"): good = a["pass_rate"] == 1.0 and a["scored"] == len(cases.TWINS) and not a["void"]
        elif a["pass_rate"] == 1.0: good = False
    print("\n".join(out)); return 0 if good else 1


if __name__ == "__main__": sys.exit(main())
