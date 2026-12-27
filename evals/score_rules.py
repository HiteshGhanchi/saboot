"""Shared by score.py and compare.py."""
import re

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
HINDI = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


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
