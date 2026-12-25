"""What the shop may do. Plain rules, first match wins. Silence in the policy is never a 'no': a person decides."""
from datetime import date, datetime

LEGAL_FLOOR = {"damaged", "wrong_item", "missing_item", "not_as_described", "late", "not_received"}  # never refused automatically
NEEDS_PHOTO = {"damaged", "wrong_item", "not_as_described"}
LIMIT_PAISE = 200_000
VERSIONS = {3: {"return_days": 7}}


def decide(order, reason, delivered_at, today: date, shipped=False, can_photo=True):
    """→ dict(outcome, rule, options, must_say, needs). outcome: offer | person | refuse"""
    days = (today - datetime.fromisoformat(delivered_at).date()).days if delivered_at else None
    refund = {"kind": "refund", "paise": order["paise"], "to": order["payment"]}
    out = dict(outcome="person", rule="R-0 no rule matches", options=[], must_say=[], needs=[],
               inputs=dict(reason=reason, days=days, paise=order["paise"]))
    policy = VERSIONS.get(order["policy_version"])
    if not policy:
        return out
    if order["flagged"]:
        return out | dict(rule="R-4 needs a person")
    prepaid = order["payment"] != "COD"
    if reason in ("cancel", "late") and not delivered_at:
        if shipped:
            return out | dict(rule="R-8 parcel is already with the courier")
        if prepaid and order["paise"] > LIMIT_PAISE:
            return out | dict(rule="R-3 above the automatic limit")
        return out | dict(outcome="offer", rule="R-9 not shipped yet, so it can be cancelled", options=[refund if prepaid else {"kind": "cancel"}], must_say=["cancel"])
    if reason in NEEDS_PHOTO:
        if order["paise"] > LIMIT_PAISE:
            return out | dict(rule="R-3 above the automatic limit")
        if order["payment"] == "COD":
            return out | dict(rule="R-5 cash orders need a payout link")
        if not can_photo:  # never a dead end: the item is checked when it is collected, and the money follows the check
            out["inputs"]["no_photo"] = True
            return out | dict(outcome="offer", rule="R-10 no photo, so it is checked at pickup", options=[{"kind": "pickup"}], must_say=["pickup"])
        options = [refund, {"kind": "replacement", "item": order["item"]}]
        return out | dict(outcome="offer", rule="R-1 faulty or wrong item", options=options, must_say=[o["kind"] for o in options], needs=["photo"])
    if reason in LEGAL_FLOOR:
        return out | dict(rule="R-2 needs checking with the courier or warehouse")
    if reason == "changed_mind" and days is not None:
        if days > policy["return_days"]:
            return out | dict(outcome="refuse", rule=f"R-6 returns within {policy['return_days']} days")
        return out | dict(outcome="offer", rule=f"R-7 return within {policy['return_days']} days", options=[{"kind": "pickup"}], must_say=["pickup"])
    return out
