"""Shared by score.py and compare.py."""
import re


def numbers(t):
    """Amounts, dates and counts in a reply, in the form the records use."""
    t = t.replace(",", "")
    dates = re.findall(r"\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", t)
    for d in dates: t = t.replace(d, " ")
    return dates + re.findall(r"₹?\d+", t)
