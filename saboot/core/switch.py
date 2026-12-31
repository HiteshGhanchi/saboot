"""The safety switch for refunds. An alert or a person can stop them. Only a named person can start them again.

Future AGI's alert message carries no signature, so nobody can prove who sent it. That is why it may only stop money, never release it:
the worst a false alert can do is send customers to a person."""


class Switch:
    def __init__(self, db):
        self.db = db

    def stopped(self):
        """The row that stopped refunds, or None while they run."""
        r = self.db.one("SELECT * FROM switch ORDER BY id DESC LIMIT 1")
        return r if r and r["stopped"] else None

    def stop(self, why, who):
        """Stopping twice keeps the first reason, which is the one worth reading."""
        with self.db.tx():
            old = self.stopped()
            return old["id"] if old else self.db.add("switch", stopped=1, why=why, who=who, at=self.db.now())

    def start(self, who):
        with self.db.tx():
            if self.stopped():
                self.db.add("switch", stopped=0, why="checked and started again", who=who, at=self.db.now())
