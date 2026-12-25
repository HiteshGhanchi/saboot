"""A pretend payment gateway. It can time out, lose requests, repeat events and lie. It never touches real money."""
from ..core.refunds import GatewayTimeout


class Gateway:
    def __init__(self):
        self.seen, self.requests, self.mode, self.n = {}, [], "ok", 0

    def refund(self, key, paise):
        """mode: ok | timeout_after (request arrived, answer lost) | timeout_before (request lost)"""
        self.requests.append(key)
        if self.mode == "timeout_before":
            raise GatewayTimeout
        self.seen.setdefault(key, {"state": "pending", "ref": f"GW-{1000 + len(self.seen)}", "paise": paise})
        if self.mode == "timeout_after":
            raise GatewayTimeout
        return dict(self.seen[key])

    def lookup(self, key):
        if self.mode == "down":
            raise GatewayTimeout
        return dict(self.seen[key]) if key in self.seen else None

    def make_event(self, key, state, bank_ref=None):
        self.n += 1
        if key in self.seen:
            self.seen[key]["state"] = state
        return {"event_id": f"ev-{self.n}", "key": key, "state": state, "bank_ref": bank_ref}
