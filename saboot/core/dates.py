"""Working days. Holidays are a short list for the demo period, not a full bank calendar."""
from datetime import date, timedelta

HOLIDAYS = {date(2026, 12, 25), date(2027, 1, 26)}


def is_working(d):
    return d.weekday() < 5 and d not in HOLIDAYS


def add_working(d, n):
    step = 1 if n > 0 else -1
    while n:
        d += timedelta(step)
        if is_working(d):
            n -= step
    return d
