"""Help for a product that does not work: approved steps from its manual, tried one at a time.

The model only recognises which guide fits what the customer says. The steps are the company's own words, never the model's.
Every try is saved. A step that has fixed more calls moves to the front, so the next customer hears it sooner."""
import re

ENOUGH = 3  # tries before a step may move
OUTCOMES = {"fix_worked": "it works now, the problem is gone",
            "fix_failed": "they tried it, or had already tried it, and it still does not work",
            "fix_wait": "they are still doing the step, or ask for time",
            "fix_skip": "they refuse or cannot do the steps, and want a refund, a new item or a repair instead"}


class Guides:
    def __init__(self, db):
        self.db = db

    def topics(self, item):
        return {f"g{g['id']}": g["symptom"] for g in self.db.all("SELECT id,symptom FROM guides WHERE item=?", item)}

    def find(self, key, item):
        return self.db.one("SELECT * FROM guides WHERE id=? AND item=?", int(key[1:]), item) if re.fullmatch(r"g\d+", str(key)) else None

    def steps(self, guide_id):
        """Best first. A step with few tries counts as half and half, so one bad call does not move it."""
        rows = self.db.all("SELECT s.*, COUNT(t.id) tried, COALESCE(SUM(t.worked),0) fixed FROM guide_steps s LEFT JOIN tries t ON t.step_id=s.id WHERE s.guide_id=? GROUP BY s.id ORDER BY s.id", guide_id)
        return sorted(rows, key=lambda s: -((s["fixed"] + 1) / (s["tried"] + 2) if s["tried"] >= ENOUGH else .5))

    def next(self, case_id, guide_id):
        done = {t["step_id"] for t in self.db.all("SELECT step_id FROM tries WHERE case_id=?", case_id)}
        return next((s for s in self.steps(guide_id) if s["id"] not in done), None)

    def tried(self, case_id, step_id, worked):
        if not self.db.one("SELECT 1 FROM tries WHERE case_id=? AND step_id=?", case_id, step_id):
            self.db.add("tries", case_id=case_id, step_id=step_id, worked=int(worked), at=self.db.now())

    def of_case(self, case_id):
        return self.db.all("SELECT s.id,s.text,s.source,t.worked FROM tries t JOIN guide_steps s ON s.id=t.step_id WHERE t.case_id=? ORDER BY t.id", case_id)

    def report(self):
        """For the team: which steps work, and which guides need a better one."""
        return [dict(item=g["item"], symptom=g["symptom"], steps=[dict(text=s["text"], source=s["source"], tried=s["tried"], fixed=s["fixed"]) for s in self.steps(g["id"])]) for g in self.db.all("SELECT * FROM guides ORDER BY id")]
