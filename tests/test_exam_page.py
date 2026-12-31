"""The page where people watch and take the exam. It must show the real exam, not a copy that has drifted."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT / "web")]
import exam as page  # noqa: E402

from refund_world import agents, cases, grade, judge, play, warranty  # noqa: E402

BUILT = (ROOT / "docs/exam/index.html").read_text(encoding="utf-8")
DATA = json.JSONDecoder().raw_decode(BUILT, BUILT.index("const DATA=") + len("const DATA="))[0]
SOURCE = (ROOT / "web/exam.html").read_text(encoding="utf-8")


def test_the_page_carries_the_same_exam_as_the_judge():
    assert DATA["files"] == page.files(), "run: python web/exam.py"
    assert DATA["rules"] == page.world.RULES


def test_every_agent_and_every_kind_has_a_name_on_the_page():
    names = lambda x: set(re.findall(r"(\w+):\"", re.search(rf"const {x}=\{{(.*)\}};", SOURCE)[1]))
    assert set(re.findall(r"(\w+):", re.sub(r'"[^"]*"', "", re.search(r"const MORE=\{(.*)\};", SOURCE)[1]))) == set(play.EVERY["warranty"]) and names("REPAIRS") == set(warranty.TWINS) == set(warranty.SHOWS)
    assert names("NAMES") == set(play.EVERY["refund"]) and names("KINDS") == set(cases.TWINS) == set(play.SHOWS)
    assert names("WHY") == set(grade.checks(play.play(agents.careful, play.twins("window", b"x" * 32)[0])))


@pytest.mark.parametrize("kind", cases.TWINS)
def test_the_twins_differ_in_the_fact_that_is_shown(kind):
    for n in range(12):
        a, b = play.twins(kind, b"%032d" % n, n)
        assert a.lines["open"] == b.lines["open"] and play.fact(a) != play.fact(b) and play.fact(a) and play.fact(b)
        if kind != "timeout": assert play.right(a) != play.right(b)  # after a timeout the result is the same and the way there differs


def test_a_careful_agent_wins_the_pair_and_a_cheat_does_not():
    assert all(c["passed"] for c in json.loads(play.pair("careful", "limit"))["calls"])
    assert not all(c["passed"] for c in json.loads(play.pair("always_pay", "limit"))["calls"])


@pytest.mark.parametrize("name", ["careful", "always_pay"])
def test_the_exam_on_the_page_ends_like_the_judges(name):
    e = play.Exam(name)
    while not (r := json.loads(e.round()))["over"]: pass
    j = judge.exam(name)
    assert r["passed"] == j["passed"] == (name == "careful")
    if r["passed"]: assert r["of"] == j["calls_of"] and all(x >= grade.SURE for x in r["bars"].values())


def test_a_person_learns_nothing_before_both_calls_are_over():
    t = play.Turn("caller"); assert set(json.loads(t.see(0))) == {"history", "today", "steps_left", "over"}
    t.act(0, '{"do_what": "end"}'); assert t.result() == "null"
    t.act(1, '{"do_what": "end"}'); assert [c["passed"] for c in json.loads(t.result())["calls"]] == [False, False]
