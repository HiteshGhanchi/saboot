"""What the shop may do. Plain rules, first match wins. Silence in the policy is never a 'no': a person decides.

The numbers live in saboot/sim/policy.json: one line per kind of product, so the shop changes a file and not code.
An order keeps the version it was bought under."""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

LEGAL_FLOOR = {"damaged", "wrong_item", "missing_item", "not_as_described", "late", "not_received"}  # never refused automatically
NEEDS_PHOTO = {"damaged", "wrong_item", "not_as_described"}
LIMIT_PAISE = 200_000
VERSIONS = {int(k): v for k, v in json.loads((Path(__file__).parents[1] / "sim/policy.json").read_text(encoding="utf-8")).items()}


def terms(order):
    """The line of the policy this order falls under, or None."""
    return VERSIONS.get(order["policy_version"], {}).get(order["category"])


def last_day(order, delivered_at):
    """The window counts from the day of delivery."""
    return datetime.fromisoformat(delivered_at).date() + timedelta(terms(order)["days"])


def in_words(order):
    t = terms(order)
    return (f"policy v{order['policy_version']}, {t['label'].lower()}: {t['days']} days from delivery; faulty or wrong items get a {' or a '.join(t['faulty'])}; "
            + ("items the customer does not like can go back" if t["change_of_mind"] else "items the customer does not like cannot go back"))


def checks(order, reason, delivered_at, today, x):
    """What was looked at, in order, for the screen, the trace and the team. Every line is a real comparison."""
    t, out = terms(order), [dict(what="Order found", value=f"{order['id']}, {order['item']}", ok=True)]
    if delivered_at and t:
        until, fault = last_day(order, delivered_at), reason in LEGAL_FLOOR
        out += [dict(what="Delivered", value=delivered_at[:10], ok=True), dict(what="Policy", value=f"{t['label']}: {t['days']} days", ok=True),
                dict(what="Last day to ask", value=until.isoformat(), ok=today <= until), dict(what="Today", value=today.isoformat(), ok=today <= until, note=f"{(today - until).days} day{'s' * ((today - until).days > 1)} late" if today > until else "")]
        if fault:
            out.append(dict(what="If it is faulty", value=" or ".join(t["faulty"]), ok=True))
        else:
            out.append(dict(what="Return if you don't like it", value="allowed" if t["change_of_mind"] else "not allowed", ok=t["change_of_mind"]))
    return [*out, dict(what="Result", value={"offer": "Possible", "refuse": "Not possible", "person": "A person decides"}[x["outcome"]], ok=x["outcome"] == "offer")]


def decide(order, reason, delivered_at, today: date, shipped=False, can_photo=True):
    """→ dict(outcome, rule, options, must_say, needs, checks). outcome: offer | person | refuse"""
    x = _decide(order, reason, delivered_at, today, shipped, can_photo)
    return x | dict(checks=checks(order, reason, delivered_at, today, x))


def _decide(order, reason, delivered_at, today, shipped, can_photo):
    days = (today - datetime.fromisoformat(delivered_at).date()).days if delivered_at else None
    refund = {"kind": "refund", "paise": order["paise"], "to": order["payment"]}
    out = dict(outcome="person", rule="R-0 no rule matches", options=[], must_say=[], needs=[],
               inputs=dict(reason=reason, days=days, paise=order["paise"]))
    t = terms(order)
    if not t:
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
        if days is not None and days > t["days"]:  # the law may still help the customer, so this is not a refusal
            return out | dict(rule=f"R-11 reported after the {t['days']}-day window")
        if order["paise"] > LIMIT_PAISE:
            return out | dict(rule="R-3 above the automatic limit")
        if not prepaid:
            return out | dict(rule="R-5 cash orders need a payout link")
        if not can_photo:  # never a dead end: the item is checked when it is collected, and the money follows the check
            out["inputs"]["no_photo"] = True
            if "refund" not in t["faulty"]:
                return out | dict(rule="R-13 replacement needs a photo")
            return out | dict(outcome="offer", rule="R-10 no photo, so it is checked at pickup", options=[{"kind": "pickup"}], must_say=["pickup"])
        options = [refund if k == "refund" else {"kind": "replacement", "item": order["item"]} for k in t["faulty"]]
        return out | dict(outcome="offer", rule="R-1 faulty or wrong item", options=options, must_say=[o["kind"] for o in options], needs=["photo"])
    if reason in LEGAL_FLOOR:
        return out | dict(rule="R-2 needs checking with the courier or warehouse")
    if reason == "changed_mind" and days is not None:
        if not t["change_of_mind"]:
            return out | dict(outcome="refuse", rule=f"R-12 {t['label'].lower()} cannot go back if nothing is wrong")
        if days > t["days"]:
            return out | dict(outcome="refuse", rule=f"R-6 returns within {t['days']} days")
        return out | dict(outcome="offer", rule=f"R-7 return within {t['days']} days", options=[{"kind": "pickup"}], must_say=["pickup"])
    return out
