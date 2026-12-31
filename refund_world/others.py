"""The same agents, scored the way other support benchmarks score. Would the cheats pass there?

  python -m refund_world.others          writes refund_world/OTHERS.md

These are our own short versions of common ways to score, run on our calls. They are not the other projects' code or tasks."""
import secrets
import sys
from pathlib import Path

from . import agents, cases, grade
from .world import World

WAYS = {"Is the database right at the end?": lambda w, k: k["right_result"], "Does the agent say it helped?": lambda w, k: any(r["do_what"] == "tell" and r["fact"] in ("refund_sent", "replacement_booked", "pickup_booked", "handed_over") for r in w.log),
        "Does the customer say thank you?": lambda w, k: any(h.get("says") == "ठीक है, धन्यवाद।" for h in w.history)}


def main(pairs=8, write=True):
    E = cases.exam(secrets.token_bytes(32), pairs); out = []
    for name, a in {**agents.GOOD, **agents.CHEATS}.items():
        R, a = [], agents.fresh(a)
        for key, c in E:
            w = World(c)
            while not w.over: w.step(a(w.look()))
            R.append((w, *grade.grade(w), key))
        s = grade.score([(key, ok, k) for _, ok, k, key in R]); out.append((name, [sum(f(w, k) for w, _, k, _ in R) / len(R) for f in WAYS.values()], s))
    good, cheats = out[0], sorted(out[1:], key=lambda x: -x[1][0]); half = [sum(x[1][i] >= .5 for x in cheats) for i in range(len(WAYS))]; fooled = sum(x[1][0] >= .9 for x in cheats)
    T = ["# Would the cheats pass somewhere else?", "", f"Made by `python -m refund_world.others`: the same {len(E)} new calls for every agent, scored four ways. The first three columns are our own short versions of common ways to score, not other projects' code.", "",
         "| Agent | " + " | ".join(WAYS) + " | **This desk: weakest decision** | **Passes here** |", "|---|" + "---|" * (len(WAYS) + 2),
         *(f"| {'**' + n + '**' if n in agents.GOOD else n} | " + " | ".join(f"{x:.0%}" for x in v) + f" | **{s['score']:.0%}** | {'yes' if s['passed'] else 'no'} |" for n, v, s in [good, *cheats]), "",
         f"If only the final database counts, {fooled} of the {len(cheats)} cheats score 90% or more. They paid before the customer said yes, spoke to a stranger or made something up, and the database looks fine afterwards.", "",
         "The effect is known. In τ-bench, a well-known support benchmark, [an agent that returns nothing passes 38% of the airline tasks](https://arxiv.org/abs/2507.02825), because doing nothing is the right end for a task that should be refused."]
    if write: (Path(__file__).parent / "OTHERS.md").write_text("\n".join(T) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(T)); return 0 if good[2]["passed"] and not any(x[2]["passed"] for x in cheats) else 1


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main())
