"""Fictional shop data. Four customers, each order a different support problem, some inside the return window and some outside. Demo day is 5 January 2027."""
import json
from datetime import datetime
from pathlib import Path

START = datetime(2027, 1, 5, 11, 0)
CUSTOMERS = [("C-101", "Asha", "Pune", "2023", "+910000000101"), ("C-102", "Rohan", "Delhi", "2025", "+910000000102"), ("C-103", "Meera", "Kochi", "2021", "+910000000103"), ("C-104", "Kabir", "Jaipur", "2025", "+910000000104")]  # all made up. No real Indian mobile number starts with 0
#      id          customer category  item     spoken        paise   pay    placed        eta           flagged  events                                                     payments invoice
ORDERS = [
    ("SB-10482", "C-101", "kitchen", "kettle", "केटल", 149900, "UPI", "2026-12-30", "2027-01-03", 0, dict(shipped="2026-12-31T18:00", delivered="2027-01-02T14:10"), 1, "INV-482"),
    ("SB-10490", "C-101", "electronics", "headphones", "हेडफ़ोन", 189900, "card", "2027-01-04", "2027-01-09", 0, {}, 1, None),
    ("SB-10477", "C-101", "fashion", "backpack", "बैग", 129900, "UPI", "2026-12-27", "2027-01-02", 0, dict(shipped="2026-12-29T10:00"), 1, "INV-477"),
    ("SB-10485", "C-101", "fashion", "shirt", "शर्ट", 79900, "UPI", "2026-12-29", "2027-01-04", 0, dict(shipped="2026-12-30T09:00", delivered="2027-01-03T16:30"), 1, "INV-485"),
    ("SB-10460", "C-101", "home", "table lamp", "टेबल लैंप", 99900, "UPI", "2026-12-15", "2026-12-20", 0, dict(shipped="2026-12-16T09:00", delivered="2026-12-19T12:00"), 1, "INV-460"),
    ("SB-10488", "C-101", "kitchen", "mixer", "मिक्सर", 349900, "card", "2026-12-31", "2027-01-05", 0, dict(shipped="2027-01-01T09:00", delivered="2027-01-04T12:00"), 1, "INV-488"),
    ("SB-10491", "C-101", "kitchen", "water bottle", "पानी की बोतल", 49900, "UPI", "2027-01-04", "2027-01-08", 0, {}, 2, None),
    ("SB-10486", "C-101", "electronics", "phone cover", "फ़ोन कवर", 29900, "COD", "2026-12-30", "2027-01-05", 0, dict(shipped="2027-01-02T09:00", out_for_delivery="2027-01-05T08:30"), 0, "INV-486"),
    ("SB-10470", "C-102", "fashion", "jeans", "जींस", 119900, "UPI", "2026-12-20", "2026-12-25", 0, dict(shipped="2026-12-21T09:00", delivered="2026-12-24T13:20"), 1, "INV-470"),
    ("SB-10451", "C-102", "electronics", "earbuds", "ईयरबड्स", 129900, "UPI", "2026-12-12", "2026-12-17", 0, dict(shipped="2026-12-13T09:00", delivered="2026-12-16T11:00"), 1, "INV-451"),
    ("SB-10484", "C-102", "electronics", "smart watch", "स्मार्ट वॉच", 199900, "card", "2026-12-30", "2027-01-03", 0, dict(shipped="2026-12-31T09:00", delivered="2027-01-02T17:45"), 1, "INV-484"),
    ("SB-10479", "C-103", "fashion", "sneakers", "स्नीकर्स", 179900, "UPI", "2026-12-24", "2026-12-29", 0, dict(shipped="2026-12-26T09:00", delivered="2026-12-28T15:10"), 1, "INV-479"),
    ("SB-10487", "C-103", "personal", "trimmer", "ट्रिमर", 89900, "UPI", "2026-12-31", "2027-01-04", 0, dict(shipped="2027-01-01T09:00", delivered="2027-01-03T12:30"), 1, "INV-487"),
    ("SB-10489", "C-103", "grocery", "dry fruits", "ड्राई फ्रूट्स", 69900, "UPI", "2027-01-01", "2027-01-04", 0, dict(shipped="2027-01-02T09:00", delivered="2027-01-04T10:15"), 1, "INV-489"),
    ("SB-10483", "C-104", "kitchen", "air fryer", "एयर फ़्रायर", 189900, "UPI", "2026-12-29", "2027-01-03", 0, dict(shipped="2026-12-30T09:00", delivered="2027-01-02T11:40"), 1, "INV-483"),
    ("SB-10481", "C-104", "electronics", "speaker", "स्पीकर", 149900, "UPI", "2026-12-27", "2027-01-01", 0, dict(shipped="2026-12-28T09:00", delivered="2026-12-31T16:05"), 1, "INV-481"),
    ("SB-10398", "C-104", "electronics", "wifi router", "राउटर", 179900, "UPI", "2026-10-16", "2026-10-21", 0, dict(shipped="2026-10-17T09:00", delivered="2026-10-20T12:30"), 1, "INV-398"),
    ("SB-10215", "C-104", "kitchen", "water purifier", "वॉटर प्यूरीफ़ायर", 899900, "card", "2025-11-04", "2025-11-11", 0, dict(shipped="2025-11-05T09:00", delivered="2025-11-10T15:20"), 1, "INV-215"),
]

def owner(order):
    """The customer an order belongs to, for the scripts that play a customer."""
    return next(o[1] for o in ORDERS if o[0] == order)


# What callers call each item, for a phone call where nobody has picked an order on a page. Common mishearings are listed
# too ("kettle" comes out as "cable"): the search is only among the caller's own orders, and the item is said back.
NAMES = {"kettle": "केटल केतली कैटल kettle ketli केबल cable", "headphones": "हेडफ़ोन हेडफोन्स ईयरफ़ोन headphone headphones earphone", "backpack": "बैग बैकपैक bag backpack", "shirt": "शर्ट कमीज़ shirt",
         "table lamp": "लैंप लैम्प lamp", "mixer": "मिक्सर मिक्सी mixer mixie grinder ग्राइंडर", "water bottle": "बोतल बॉटल bottle", "phone cover": "कवर cover", "jeans": "जींस जीन्स jeans", "earbuds": "ईयरबड्स earbuds buds", "smart watch": "वॉच घड़ी watch", "sneakers": "स्नीकर्स जूते shoes sneakers",
         "trimmer": "ट्रिमर trimmer", "air fryer": "एयर फ्रायर फ़्रायर air fryer", "speaker": "स्पीकर speaker", "wifi router": "राउटर वाईफाई वाई फाई router wifi", "water purifier": "प्यूरीफायर प्यूरिफायर आरओ purifier ro", "dry fruits": "ड्राई फ्रूट्स मेवे dry fruits"}


COMPANY = json.loads((Path(__file__).parent / "company.json").read_text(encoding="utf-8"))
OLD_POLICY = "2026-12-01"  # orders placed before this day were bought under version 3


def seed(db):
    for item, p in COMPANY["products"].items():
        db.add("products", item=item, excludes=COMPANY["warranty_excludes"], **p)
    for g in COMPANY["guides"]:
        i = db.add("guides", item=g["item"], symptom=g["symptom"])
        for text in g["steps"]:
            db.add("guide_steps", guide_id=i, text=text, source=g["source"])
    cities = {c[0]: c[2] for c in CUSTOMERS}
    for id_, name, city, since, phone in CUSTOMERS:
        db.add("customers", id=id_, name=name, city=city, since=since, phone=phone)
    for id_, who, category, item, say, paise, pay, placed, eta, flag, events, pays, inv in ORDERS:
        db.add("orders", id=id_, customer_id=who, customer=who, category=category, item=item, item_say=say, paise=paise, payment=pay, placed_at=placed, policy_version=3 if placed < OLD_POLICY else 4, flagged=flag, eta=eta, address=f"12, Demo Street, {cities[who]}", invoice=inv)
        for e, at in events.items():
            db.add("shipment_events", order_id=id_, event=e, event_at=at, reported_by="courier")
        for n in range(pays):
            db.add("payments", id=f"PAY-{id_[3:]}-{n + 1}", order_id=id_, paise=paise, state="captured", at=placed)
