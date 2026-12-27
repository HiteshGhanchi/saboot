"""How Saboot gets better without making things up.

1. A caller asks something the records cannot answer. Saboot says so, and the question is kept as a gap.
2. A person on the team writes the answer and says where it is written.
3. The answer has to pass the checks here and a Future AGI eval, and then a named person approves it.
4. From the next call on, Saboot may say it, word for word. What helped is counted, and an answer that does not help is taken back.

The model only recognises that a question is about an approved topic. It never writes or changes the answer."""
import json
import re

from . import hearing
from .numbers import number

DAYS = hearing.W("आज कल परसों aaj kal parso today tomorrow tonight")
PULL = 2  # an answer that failed this often, and more often than it helped, goes back to the team


def spoken(text):
    """Digits become words, because the voice reads only Hindi."""
    return re.sub(r"\d+", lambda m: number(int(m[0])), text.replace("₹", "").replace(",", "")) if len(max(re.findall(r"\d+", text) or ["0"], key=len)) < 8 else text


def problems(question, answer, source):
    """Reasons an answer may not be used, found without any model. An empty list means it may go to the eval."""
    out = []
    if len(question.strip()) < 5: out.append("Write the question the customer asks.")
    if not 10 <= len(answer.strip()) <= 220: out.append("The answer must be one or two short sentences.")
    if len(source.strip()) < 10: out.append("Say what the source says. Without proof there is no answer.")
    if not re.search(r"[\u0900-\u097f]", answer) or re.search(r"[A-Za-z]", answer): out.append("Write the answer in Hindi letters, because the voice reads it aloud.")
    if set(hearing.words(answer)) & DAYS: out.append("Do not say today or tomorrow. The answer is used on other days too.")
    if "₹" in answer or "रुप" in answer: out.append("Do not promise an amount. Amounts come from the order.")
    missing = [n for n in re.findall(r"\d+", answer) if n not in re.findall(r"\d+", source)]
    if missing: out.append("Not in the source: " + ", ".join(missing))
    return out


class Learned:
    def __init__(self, db):
        self.db = db

    def gap(self, case_id, question):
        """The same case asking twice is one gap."""
        if len(question.strip()) > 4 and not self.db.one("SELECT 1 FROM gaps WHERE case_id=? AND question=?", case_id, question):
            self.db.add("gaps", case_id=case_id, question=question, state="open", at=self.db.now())

    def topics(self, category):
        """A kettle's warranty is not a watch's, so an answer belongs to one kind of product, or to all."""
        return {f"k{a['id']}": f"{a['question']} → {a['text']}" for a in self.db.all("SELECT id,question,text FROM answers WHERE state='approved' AND category IN (?,'all')", category)}

    def answer(self, key, category):
        return self.db.one("SELECT * FROM answers WHERE id=? AND state='approved' AND category IN (?,'all')", int(key[1:]), category) if re.fullmatch(r"k\d+", str(key)) else None

    def draft(self, category, question, answer, source, by, gap=None):
        wrong = problems(question, answer, source)
        if wrong:
            return None, wrong
        return self.db.add("answers", category=category, question=question.strip(), text=answer.strip(), source=source.strip(), written_by=by, gap_id=gap, state="draft", at=self.db.now()), []

    def checked(self, id_, passed, why, by):
        self.db.set("answers", id_, eval_passed=None if passed is None else int(passed), eval_reason=str(why)[:600], eval_by=by)

    def approve(self, id_, by):
        a = self.db.one("SELECT * FROM answers WHERE id=?", id_)
        if not a or a["state"] not in ("draft", "paused") or a["eval_passed"] != 1 or not by.strip():
            return False
        self.db.set("answers", id_, state="approved", approved_by=by.strip(), used=0, failed=0)
        if a["gap_id"]:
            q = self.db.one("SELECT question FROM gaps WHERE id=?", a["gap_id"])
            self.db.c.execute("UPDATE gaps SET state='answered' WHERE question=?", (q["question"],))
        return True

    def used(self, id_):
        self.db.c.execute("UPDATE answers SET used=used+1 WHERE id=?", (id_,))

    def did_not_help(self, id_):
        self.db.c.execute("UPDATE answers SET failed=failed+1 WHERE id=?", (id_,))
        self.db.c.execute("UPDATE answers SET state='paused', eval_passed=NULL WHERE id=? AND failed>=? AND failed*2>used", (id_, PULL))
