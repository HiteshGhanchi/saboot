"""The scores we publish have to follow from the raw Future AGI verdicts, and nothing private may be in them."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))
import evidence as E


def test_published_scores_follow_from_the_verdicts(): assert E.check() == 0


def test_a_changed_reply_loses_its_verdict(tmp_path, monkeypatch):
    """A verdict belongs to the exact words it judged, so an edited call cannot keep its pass."""
    for f in E.HERE.glob("*.jsonl"): (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    c = E.rows(tmp_path / "calls.jsonl"); c[0]["turns"][-1]["reply"] += " पक्का।"; E.write(tmp_path / "calls.jsonl", c)
    monkeypatch.setattr(E, "HERE", tmp_path); assert "31 of 31" in "\n".join(E.scores()[1])


def test_failed_verdicts_are_published_too():
    older = [x for x in E.before_after() if not x[3]]; assert len(older) == 16 and sum(bool(x[2]) and all(v["passed"] for v in x[2]) for x in older) == 11


def test_nothing_private_is_published():
    for f in E.HERE.glob("*.jsonl"):
        t = re.sub(r'"(trace|span|parent|start|user\.id)": ?("[0-9a-f]+"|\d+)', "", f.read_text(encoding="utf-8"))
        assert not re.search(r"[A-Z]:\\\\|gsk_|nvapi|(?<![\dA-Fa-f])[6-9]\d{9}(?![\dA-Fa-f])|[\w.]+@[\w-]+\.\w+", t), f.name
