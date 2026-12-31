"""Turns evidence ids such as F12 or P3 into the record behind them, in plain words. Traces and evals read these."""
import json
from datetime import date

from .numbers import day, rupees
from .policy import in_words, warranty_until


def _d(iso):
    return day(date.fromisoformat(iso[:10]))[1] + " " + iso[:4]


def record(db, order, id_):
    kind, n = id_[:1], id_[1:]
    if n.isdigit() and kind in "FDAPH":
        n = int(n)
        if kind == "F":
            f = db.one("SELECT * FROM facts WHERE id=?", n)
            v = rupees(int(f["value"]))[1] if f["kind"] in ("paid", "short_paid") else _d(f["value"]) if f["value"][:4].isdigit() and "-" in f["value"] else f["value"]
            return f"{f['kind'].replace('_', ' ')}: {v} ({f['source']}, {f['strength']})"
        if kind == "D":
            d = db.one("SELECT * FROM decisions WHERE id=?", n)
            opts = ", ".join(o["kind"] + (" of " + rupees(o["paise"])[1] if o.get("paise") else "") for o in json.loads(d["options"]))
            return f"decision: {d['outcome']} under rule {d['rule']}; allowed: {opts or 'nothing automatic'}; {in_words(order)}" + "; checked: " + ", ".join(f"{c['what'].lower()} {c['value']}" for c in json.loads(d['checks'] or '[]'))
        if kind == "A":
            a = db.one("SELECT * FROM actions WHERE id=?", n)
            return f"{a['kind']}{' of ' + rupees(a['paise'])[1] if a['paise'] else ''}: {a['state']}" + (f", gateway reference {a['gateway_ref']}" if a["gateway_ref"] else "") + (f", bank reference {a['bank_ref']}" if a["bank_ref"] else "")
        if kind == "P":
            p = db.one("SELECT * FROM promises WHERE id=?", n)
            return f"promise about {p['about']}: due {_d(p['due_on'])}, checked {_d(p['check_on'])}, basis {p['basis']}, owner {p['owner']}"
        h = db.one("SELECT * FROM heard_values WHERE id=?", n)
        return f"amount heard from the customer: {rupees(int(h['value']))[1]} ({h['state']})"
    if kind == "G" and n.isdigit():
        s = db.one("SELECT s.*,g.symptom FROM guide_steps s JOIN guides g ON g.id=s.guide_id WHERE s.id=?", int(n))
        return f"approved step for “{s['symptom']}” from {s['source']}: {s['text']}"
    if kind == "S" and n.isdigit():
        s = db.one("SELECT * FROM switch WHERE id=?", int(n))
        return f"all refunds stopped by {s['who']}: {s['why']}"
    if id_ == "product":
        came = db.one("SELECT event_at FROM shipment_events WHERE order_id=? AND event='delivered'", order["id"])
        until = came and warranty_until(order, came["event_at"])
        return f"product {order['sku']}, {order['model']}: {order['stock']} in stock" + (f", expected again {_d(order['restock_on'])}" if order["restock_on"] else "") + (f"; warranty {order['warranty_months']} months from delivery, until {_d(until.isoformat())}, does not cover {order['excludes']}" if until else "; no warranty on record")
    if kind == "K" and n.isdigit():
        a = db.one("SELECT * FROM answers WHERE id=?", int(n))
        return f"answer approved by {a['approved_by']} to “{a['question']}”: {a['text']} Source: {a['source']}"
    if id_.startswith("PAY-"):
        p = db.one("SELECT * FROM payments WHERE id=?", id_)
        return f"payment {id_}: {rupees(p['paise'])[1]}, {p['state']}"
    if id_ == "orders.eta":
        return f"estimated delivery: {_d(order['eta'])}"
    if id_.startswith("policy v"):
        return in_words(order)
    if id_.startswith("gateway:"):
        return id_ + f"; today is {_d(db.now())}"
    return {"system": "the language model could not be reached", "customer request": "the customer asked for this", "orders.payment": "this order is cash on delivery", "actions: none": "no refund or replacement has been requested for this order"}.get(id_, id_)


def records(db, order, lines):
    """Everything the given lines rest on, starting with the order itself."""
    ids = list(dict.fromkeys(e for u in lines for e in u["evidence"]))
    head = f"today is {_d(db.now())}; order {order['id']}: {order['item']}, {rupees(order['paise'])[1]}, paid by {order['payment']}"
    sent = [f"{e['event'].replace('_', ' ')} {_d(e['event_at'])}" for e in db.all("SELECT * FROM shipment_events WHERE order_id=? ORDER BY event_at", order["id"])]
    head += "; courier records so far: " + (", ".join(sent) or "none, not shipped yet")
    return [head, *(f"{i} = {record(db, order, i)}" for i in ids)]
