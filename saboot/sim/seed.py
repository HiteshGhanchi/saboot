"""Fictional shop data. One customer, eight orders, each a different support problem. Demo day is 5 January 2027."""
from datetime import datetime

START = datetime(2027, 1, 5, 11, 0)
#      id          item             spoken        paise   pay    placed        eta           flagged  events                                                     payments invoice
ORDERS = [
    ("SB-10482", "kettle", "केटल", 149900, "UPI", "2026-12-30", "2027-01-03", 0, dict(shipped="2026-12-31T18:00", delivered="2027-01-02T14:10"), 1, "INV-482"),
    ("SB-10490", "headphones", "हेडफ़ोन", 189900, "card", "2027-01-04", "2027-01-09", 0, {}, 1, None),
    ("SB-10477", "backpack", "बैग", 129900, "UPI", "2026-12-27", "2027-01-02", 0, dict(shipped="2026-12-29T10:00"), 1, "INV-477"),
    ("SB-10485", "shirt", "शर्ट", 79900, "UPI", "2026-12-29", "2027-01-04", 0, dict(shipped="2026-12-30T09:00", delivered="2027-01-03T16:30"), 1, "INV-485"),
    ("SB-10460", "table lamp", "टेबल लैंप", 99900, "UPI", "2026-12-15", "2026-12-20", 0, dict(shipped="2026-12-16T09:00", delivered="2026-12-19T12:00"), 1, "INV-460"),
    ("SB-10488", "mixer", "मिक्सर", 349900, "card", "2026-12-31", "2027-01-05", 0, dict(shipped="2027-01-01T09:00", delivered="2027-01-04T12:00"), 1, "INV-488"),
    ("SB-10491", "water bottle", "पानी की बोतल", 49900, "UPI", "2027-01-04", "2027-01-08", 0, {}, 2, None),
    ("SB-10486", "phone cover", "फ़ोन कवर", 29900, "COD", "2026-12-30", "2027-01-05", 0, dict(shipped="2027-01-02T09:00", out_for_delivery="2027-01-05T08:30"), 0, "INV-486"),
]

# What callers call each item, for a phone call where nobody has picked an order on a page. Common mishearings are listed
# too ("kettle" comes out as "cable"): the search is only among the caller's own orders, and the item is said back.
NAMES = {"kettle": "केटल केतली कैटल kettle ketli केबल cable", "headphones": "हेडफ़ोन हेडफोन्स ईयरफ़ोन headphone headphones earphone", "backpack": "बैग बैकपैक bag backpack", "shirt": "शर्ट कमीज़ shirt",
         "table lamp": "लैंप लैम्प lamp", "mixer": "मिक्सर मिक्सी mixer mixie grinder ग्राइंडर", "water bottle": "बोतल बॉटल bottle", "phone cover": "कवर cover"}


def seed(db):
    for id_, item, say, paise, pay, placed, eta, flag, events, pays, inv in ORDERS:
        db.add("orders", id=id_, customer="Asha (fictional)", item=item, item_say=say, paise=paise, payment=pay, placed_at=placed, policy_version=3, flagged=flag, eta=eta, address="12, Demo Street, Pune", invoice=inv)
        for e, at in events.items():
            db.add("shipment_events", order_id=id_, event=e, event_at=at, reported_by="courier")
        for n in range(pays):
            db.add("payments", id=f"PAY-{id_[3:]}-{n + 1}", order_id=id_, paise=paise, state="captured", at=placed)
