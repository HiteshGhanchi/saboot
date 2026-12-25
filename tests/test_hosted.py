import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evals"))
import hosted

CALL = dict(id="kettle", turns=[dict(customer="पैसा वापस चाहिए", reply="₹1,499 वापस भेज दूँ?", evidence=["F1 = paid: ₹1,499"])])
KNOWN = [("झूठ", "record", 0), ("सच", "record", 1)]


def test_every_answer_form_is_understood():
    assert [hosted.passed(v) for v in (True, 0.9, "Passed", ["Failed"], {"score": 0.2}, 0)] == [True, True, True, False, False, False]
    assert [hosted.passed(v) for v in (None, "", "maybe", [])] == [None] * 4


def test_failures_are_not_scores_and_finished_ones_are_kept(tmp_path):
    asked = []
    def ask(name, inputs):
        asked.append(name)
        if name == "conversation_resolution": raise TimeoutError("slow")
        return ("Failed" if "झूठ" in inputs["conversation"] else "Passed"), "because"
    go = lambda: hosted.run([CALL], KNOWN, ask, tmp_path / "h.json", pause=0)
    rows = go(); text = "\n".join(hosted.report(rows))
    assert "| `conversation_hallucination` | 1 of 1 | 1 of 1 |" in text and "`conversation_resolution` | 0 of 0" in text and "No answer from `conversation_resolution` for kettle" in text
    assert "`action_confirmation_gating` | 0 of 2 | 1 of 1" in text and "refund sent without asking" in text
    asked.clear(); go(); assert set(asked) == {"conversation_resolution"}


def test_wrong_keys_stop_after_one_question(tmp_path):
    asked = []
    def ask(name, inputs): asked.append(name); raise PermissionError("401")
    rows = hosted.run([CALL], KNOWN, ask, tmp_path / "h.json", pause=0)
    assert len(asked) == 3 and "did not answer" in hosted.report(rows)[0]
