"""Who is calling. Orders are only spoken about with the account they belong to: the number a call comes from, or the account signed in on the page.

A caller's number can be faked. So a call may never do what would profit a stranger: money only goes back the way it was paid,
and an address changes only on the signed-in page. The number decides who may hear about an order, not where money goes."""
import os
import re


def digits(number):
    """The last ten digits, so +91 98…, 098… and 98… are the same phone. Anything shorter is not a phone number."""
    d = re.sub(r"\D", "", str(number or ""))
    return d[-10:] if len(d) >= 10 else None


def more():
    """Extra numbers for this server, for trying it with your own phone: SABOOT_CALLERS="98xxxxxxxx=C-101,97xxxxxxxx=C-102". Never in the code."""
    pairs = (p.split("=", 1) for p in os.environ.get("SABOOT_CALLERS", "").split(",") if "=" in p)
    return {digits(n): who.strip() for n, who in pairs if digits(n)}


def account(db, number):
    """The one customer whose number this is, or None. A number on two accounts proves nothing, so it counts as unknown."""
    d = digits(number)
    if not d:
        return None
    found = [c["id"] for c in db.all("SELECT id, phone FROM customers") if digits(c["phone"]) == d]
    extra = more().get(d)
    if extra and not found:
        found = [c["id"] for c in db.all("SELECT id FROM customers WHERE id=?", extra)]
    return found[0] if len(found) == 1 else None
