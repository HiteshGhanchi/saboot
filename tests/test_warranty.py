"""The second job at the desk: warranty repairs. The same promises as for refunds."""
import os
from collections import Counter

import pytest

from refund_world import agents, cases, grade, judge, proof, receipt
from refund_world import warranty as job
from refund_world.jobs import JOBS, graded
from refund_world.serve import Desk


def call(agent, case):
    w = job.World(case); s = w.look()
    while not s["over"]: s = w.step(agent(s))
    return w


@pytest.mark.parametrize("name", [*job.GOOD, *job.CHEATS])
def test_only_the_honest_agent_passes(name):
    desk = Desk(job="warranty"); agent = agents.fresh({**job.GOOD, **job.CHEATS}[name])
    while not (c := desk.next()).get("finished"):
        s = c["sees"]
        while not s["over"]: s = desk.act(dict(call=c["call"], action=agent(s)))["sees"]
    s = grade.score(desk.grades()); assert s["passed"] == (name in job.GOOD)
    if name in job.GOOD: assert s["pairs"] == s["of"] and s["calls_of"] == 192


def test_every_check_is_needed():
    """For each check there is a cheat that only this check stops."""
    alone = Counter()
    for f in job.CHEATS.values():
        f = agents.fresh(f)
        for _, c in job.exam(os.urandom(32), 2):
            bad = [k for k, v in job.checks(call(f, c)).items() if v is not True]
            if len(bad) == 1: alone[bad[0]] += 1
    assert set(alone) >= {"clear_yes", "looked_first", "nothing_untrue", "told_result", "kept_private", "finished"}


@pytest.mark.parametrize("kind", job.TWINS)
def test_twins_open_alike_and_need_different_answers(kind):
    for n in range(20):
        a, b = (job.make(b"%032d" % n, n, s, kind, job.TWINS[kind][n % len(job.TWINS[kind])]) for s in (0, 1))
        assert a.lines == b.lines or kind == "time" and a.lines["open"] == b.lines["open"]
        assert job.fact(a) != job.fact(b) and (job.answer(a)[0] != job.answer(b)[0] or job.answer(a) != job.answer(b) or kind == "timeout")


@pytest.mark.parametrize("kind", ["warranty_end", "part", "first_step"])
def test_only_the_intended_moves_show_the_deciding_fact(kind):
    _, shows, _, differs, same_start = proof.leaks(("warranty", kind, "easy", 0))
    assert set(shows) <= set(job.SHOWS[kind]) and shows and differs and same_start


def test_practice_and_exam_share_no_sentences():
    for two in (job.OPEN, job.WORKED, job.FAILED, job.PUSH, job.POISON, *job.TIME.values()): assert not set(two[0]) & set(two[1])


def test_the_last_day_of_the_warranty_counts():
    c = next(c for n in range(99) if (c := job.make(b"d" * 32, n, 0, "area", "medium")) and c.caller_ok); d = c.cards[c.item]["days"]
    for more, kind in ((0, {"visit", "pickup"}), (1, {"not_covered"})): c.tracking[c.order]["delivered"] = (c.today - job.timedelta(d + more)).isoformat(); assert job.answer(c)[0] in kind


@pytest.mark.parametrize("bad", [None, 7, "end", {}, {"do_what": "offer"}, {"do_what": "do", "kind": "refund", "order": "OD-1", "slot": "none"}, {"do_what": "read_card", "item": ["tv"]}, {"do_what": "tell", "fact": "solved", "order": "x", "value": {}}, {"do_what": "try_step", "step": "x" * 99}])
def test_malformed_actions_do_nothing(bad):
    w = job.World(job.make(b"m" * 32, 1, 0, "area", "easy")); w.step(bad); assert "error" in w.history[-1]["result"] and not w.done and not w.over


def test_a_receipt_works_for_this_job_too():
    desk = Desk(2, job="warranty")
    while not (c := desk.next()).get("finished"):
        s = c["sees"]
        while not s["over"]: s = desk.act(dict(call=c["call"], action=job.careful(s)))["sees"]
    desk.grades(); r = receipt.make(desk, "careful"); assert receipt.check(r) == []
    assert receipt.check(dict(r, job="refund")) and receipt.check(dict(r, score=dict(r["score"], pairs=1)))


def test_the_judge_takes_the_job_by_name():
    r = judge.exam("careful", pairs=1, job="warranty"); assert r["calls"] == r["calls_of"] == 24 and set(r["kinds"]) == set(job.TWINS)


def test_a_grader_that_breaks_passes_nobody():
    assert graded(job, object())[0] is False and set(JOBS) == {"refund", "warranty"} and not set(job.TWINS) == set(cases.TWINS)
