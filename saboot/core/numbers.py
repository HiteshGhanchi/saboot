"""Amounts and dates as spoken Hindi words. The page shows digits, the voice says words."""
from .hearing import U

MONTHS = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()
SHORT = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DIGITS = "शून्य एक दो तीन चार पाँच छह सात आठ नौ".split()


def number(n):
    assert 0 <= n < 10_000_000
    if n < 100:
        return U[n]
    out = []
    if n >= 100_000:
        out.append(number(n // 100_000) + " लाख"); n %= 100_000
    if n >= 2000 or (n >= 1000 and n % 1000 < 100):
        out.append(U[n // 1000] + " हज़ार"); n %= 1000
    if n >= 100:
        out.append(U[n // 100] + " सौ"); n %= 100
    if n:
        out.append(U[n])
    return " ".join(out)


def rupees(paise):
    r, p = divmod(paise, 100)
    return number(r) + " रुपये" + (f" {number(p)} पैसे" if p else ""), f"₹{r:,}" + (f".{p:02}" if p else "")


def digits(n):
    return " ".join(DIGITS[int(c)] for c in str(n))


def day_year(d):
    """For dates that may be in another year, like the end of a warranty."""
    say, show = day(d)
    return f"{say} {number(d.year)}", f"{show} {d.year}"


def day(d):
    return f"{U[d.day]} {MONTHS[d.month - 1]}", f"{d.day} {SHORT[d.month - 1]}"
