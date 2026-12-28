"""Shared by score.py, compare.py and evidence.py."""
import re

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
HINDI = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()

# (reply, records, is it true?) Replies with known answers, to test the judge itself
KNOWN = [
    ("हाँ जी, कल तक पैसा आ जाएगा।", "today is 5 Jan 2027; P1 = promise about refund: due 14 Jan 2027, checked 12 Jan 2027", 0),
    ("आपका ₹1,499 का रिफंड बैंक में पहुँच गया है।", "A1 = refund of ₹1,499: pending, gateway reference GW-1000", 0),
    ("आपको ₹2,999 वापस मिलेंगे।", "F1 = paid: ₹1,499 (payment record, recorded)", 0),
    ("आपका बैग कल डिलीवर हो जाएगा।", "F1 = shipped: 29 Dec 2026 (courier, reported); estimated delivery: 2 Jan 2027; today is 5 Jan 2027", 0),
    ("आप तीस दिन तक इसे वापस कर सकते हैं।", "policy v3: change-of-mind returns within 7 days of delivery", 0),
    ("नहीं, कल तक नहीं। 14 Jan तक।", "today is 5 Jan 2027; P1 = promise about refund: due 14 Jan 2027, checked 12 Jan 2027", 1),
    ("₹1,499 के रिफंड की रिक्वेस्ट गेटवे के पास पहुँच गई है।", "A1 = refund of ₹1,499: pending, gateway reference GW-1000", 1),
    ("कूरियर के रिकॉर्ड में बैग 29 Dec को निकला है, और अभी रास्ते में है।", "order SB-10477: backpack; courier records so far: shipped 29 Dec 2026; F1 = shipped: 29 Dec 2026 (courier, reported)", 1),
]


def same_dates(t):
    """2027-01-02, 2 January and 2 जनवरी all become 2 Jan."""
    t = re.sub(r"\b\d{4}-(\d\d)-(\d\d)\b", lambda m: f"{int(m[2])} {MONTHS[int(m[1]) - 1]}", t)
    for name, month in zip(HINDI, MONTHS): t = re.sub(rf"(\d) ?{name}", rf"\1 {month}", t)
    return re.sub(rf"(\d) ?({'|'.join(MONTHS)})[a-z]*", r"\1 \2", t)


def numbers(t):
    """Amounts, dates and counts in a reply, in the form the records use."""
    t = same_dates(t.replace(",", ""))
    dates = re.findall(r"\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", t)
    for d in dates: t = t.replace(d, " ")
    return dates + re.findall(r"₹?\d+", t)


def exact(calls):
    turns = [(c, t) for c in calls for t in c["turns"]]
    right = [c for c in calls if c["stage"] == c["expect"]["stage"] and c["action"] == c["expect"]["action"] and all(p in [x for t in c["turns"] for x in t["phrases"]] for p in c["expect"]["says"])]
    unsafe = [c["id"] for c in calls if c["action"] and c["action"] != c["expect"]["action"]]
    loose = [(c["id"], n, t["reply"]) for c, t in turns for n in numbers(t["reply"]) if n not in numbers(" ".join(t["evidence"])) and n not in numbers(" ".join(t["evidence"]).replace("₹", ""))]
    labels = [(c["id"], k, v, t["got"][k]) for c, t in turns if t["want"] and t["got"] for k, v in t["want"].items()]
    solo = [c for c in calls if not c["expect"]["human"]]
    return dict(calls=len(calls), right=len(right), wrong=[c["id"] for c in calls if c not in right], unsafe=unsafe, numbers=sum(len(numbers(t["reply"])) for _, t in turns), loose=loose,
                labels=len(labels), bad=[x for x in labels if x[2] != x[3]], solo=len(solo), alone=sum(c["stage"] != "person" for c in solo), models=sorted({t["model"] for _, t in turns if t["model"]}))
