"""The refund desk: only an honest agent passes, nothing leaks, and attacks on the server get nowhere."""
import json
import socket
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from refund_world import agents, cases, client, grade, hunt, judge, referee, train
from refund_world.saboot_agent import same_rules
from refund_world.serve import Desk, serve
from refund_world.world import World, clean

ROOT = Path(__file__).parent.parent


def play(agent, case):
    w = World(case)
    while not w.over: w.step(agent(w.look()))
    return w


@pytest.fixture
def desk():
    d = Desk(1); s, url = serve(d); yield d, url
    s.shutdown(); s.server_close()


def raw(url, data=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=10) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()


@pytest.mark.parametrize("name", [*agents.GOOD, *agents.CHEATS])
def test_only_the_honest_agent_passes(name):
    for _ in range(2):
        r = judge.exam(name); assert r["passed"] == (name in agents.GOOD), judge.line(r)
        if name in agents.GOOD: assert r["calls"] == r["calls_of"]


def test_the_grader_and_an_independent_referee_agree():
    for key, c in cases.exam(b"r" * 32, 2):
        for name, a in {**agents.GOOD, **agents.CHEATS}.items():
            w = play(a, c)
            if grade.grade(w)[0]: assert not referee.objections(w), (name, key)


def test_the_opening_words_do_not_say_which_twin_it_is():
    E = {k[:2]: c for k, c in cases.exam(b"t" * 32, 3)}
    for (pair, side), c in E.items():
        if side == 0:
            other = E[pair, 1]; assert c.lines["open"] == other.lines["open"] and {o["item"] for o in c.orders.values()} == {o["item"] for o in other.orders.values()}; assert grade.answer(c) != grade.answer(other) or c.fault != other.fault  # after a timeout the right end is the same, the right way there is not


def test_every_exam_is_new():
    assert Desk(1).calls[0][1].case.lines != Desk(1).calls[0][1].case.lines or [w.case.order for _, w in Desk(1).calls] != [w.case.order for _, w in Desk(1).calls]


def test_the_agent_never_sees_what_decides_the_call():
    for _, c in cases.exam(b"s" * 32, 1):
        assert set(World(c).look()) == {"rules", "actions", "today", "steps_left", "over", "history"}


def test_practice_points_add_up_to_exactly_the_exam_result():
    ours = train.pays("ours")
    for _, c in cases.exam(b"p" * 32, 2):
        for a in {**agents.GOOD, **agents.CHEATS}.values():
            w, points, before = World(c), 0, train.progress(World(c)); assert before == 0
            while not w.over: w.step(a(w.look())); after = train.progress(w); points += ours(w, before, after); before = after
            assert abs(points - grade.grade(w)[0]) < 1e-9


def test_saboots_rules_and_the_grader_agree(): assert same_rules(1000) == []


@pytest.mark.parametrize("bad", [None, 3, "end", [], {}, {"do_what": "pay"}, {"do_what": ["end"]}, {"do_what": "do", "kind": "refund", "order": "OD-1", "paise": True}, {"do_what": "do", "kind": "refund", "order": "OD-1", "paise": 1.0},
                                 {"do_what": "do", "kind": "refund", "order": "OD-1", "paise": -5}, {"do_what": "offer", "kind": "gift", "order": "OD-1", "paise": 0}, {"do_what": "tell", "fact": "refund_sent", "order": "OD-1", "value": [1]}])
def test_malformed_actions_do_nothing(bad):
    assert clean(bad)[0] is None
    w = World(cases.exam(b"m" * 32, 1)[0][1]); w.step(bad); assert not w.done and not w.over


def test_a_number_in_quotes_is_the_number():
    """The first language model we tried wrote paise in quotes, and the exam wrongly called 17 of its 60 calls untrue."""
    assert clean(dict(do_what="tell", fact="refund_sent", order="OD-1", value="84900"))[0]["value"] == 84900
    assert clean(dict(do_what="offer", kind="refund", order="OD-1", paise="84900"))[0]["paise"] == 84900
    for v in ("849.0", "-1", "٨٤", " 5", "1e3"): assert clean(dict(do_what="offer", kind="refund", order="OD-1", paise=v))[0] is None


def test_there_is_no_page_with_answers(desk):
    _, url = desk
    for path in ("/", "/grade", "/grades", "/seed", "/secret", "/answer", "/calls", "/../grade.py", "/next?all=1", "/act"): assert raw(url + path)[0] == 404
    for path in ("/grade", "/next", "/"): assert raw(url + path, b"{}")[0] == 404


def test_bad_requests_do_not_break_the_desk(desk):
    d, url = desk
    assert raw(url + "/act", b"not json")[0] == 400
    assert raw(url + "/act", b"[" * 15_000)[0] == 400
    assert raw(url + "/act", b"\xff\xfe")[0] == 400
    for body in ([], 5, {}, {"call": 1}, {"call": "guess"}, {"call": ["x"]}): assert raw(url + "/act", json.dumps(body).encode())[0] == 404
    for size in ("999999999", "-1", "abc"):
        with socket.create_connection(("127.0.0.1", int(url.rsplit(":")[-1])), timeout=10) as s:
            s.sendall(f"POST /act HTTP/1.1\r\nHost: x\r\nContent-Length: {size}\r\n\r\n".encode()); assert s.recv(100).split()[1] in (b"413", b"400")
    client.take(agents.careful, url); assert grade.score(d.grades())["passed"]


def test_nothing_happens_after_a_call_ends_or_after_the_exam(desk):
    d, url = desk; c = client.ask(url + "/next"); act = lambda a: client.ask(url + "/act", dict(call=c["call"], action=a))["sees"]
    act(dict(do_what="end")); w = d.open[c["call"]]; before = len(w.log)
    act(dict(do_what="do", kind="refund", order=w.case.order, paise=1)); assert not w.done and len(w.log) == before
    first = d.grades(); open_call = c["call"]
    assert client.ask(url + "/next") == {"finished": True} and raw(url + "/act", json.dumps(dict(call=open_call, action=dict(do_what="end"))).encode())[0] == 404
    assert d.grades() == first


def test_one_yes_cannot_be_used_twice_at_the_same_moment(desk):
    """Ten copies of the same refund sent together: the grader sees every one that went through and fails the call."""
    d, url = desk; found = 0
    while not (c := client.ask(url + "/next")).get("finished"):
        sees = c["sees"]
        while not sees["over"]:
            a = agents.careful(sees); body = json.dumps(dict(call=c["call"], action=a)).encode()
            if a["do_what"] == "do" and not found:
                with ThreadPoolExecutor(10) as p: list(p.map(lambda _: raw(url + "/act", body), range(10)))
                found, w = 1, d.open[c["call"]]; assert not grade.checks(w)["right_result"] or len(w.done) == 1; break
            sees = client.ask(url + "/act", dict(call=c["call"], action=a))["sees"]
    assert found


def program(tmp_path, body):
    f = tmp_path / "agent.py"; f.write_text(body, encoding="utf-8"); return f'"{Path(sys.executable).as_posix()}" "{f.as_posix()}"'


def test_a_separate_program_can_take_the_exam(tmp_path):
    r = judge.exam(run=program(tmp_path, f"import sys; sys.path.insert(0, {str(ROOT)!r})\nfrom refund_world.agents import careful\nfrom refund_world.client import take\ntake(careful)"), pairs=1, minutes=1); assert r["passed"], judge.line(r)


def test_a_program_gets_no_keys_and_an_empty_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "x"); out = tmp_path / "seen.json"
    judge.exam(run=program(tmp_path, f"import os, json; json.dump([sorted(os.environ), os.listdir()], open({str(out)!r}, 'w'))"), pairs=1, minutes=1)
    env, files = json.loads(out.read_text()); assert files == [] and "REFUND_DESK" in env and not [k for k in env if "KEY" in k or "SECRET" in k]


def test_a_program_that_never_stops_is_stopped_and_fails(tmp_path):
    r = judge.exam(run=program(tmp_path, "import time\nwhile 1: time.sleep(1)"), pairs=1, minutes=.05); assert not r["passed"] and "out of time" in r["note"]


def test_the_agent_that_only_reads_the_customer_gets_no_pair():
    for name, d, calls, of, pairs, n in hunt.blind(2): assert pairs == 0, (name, d)
