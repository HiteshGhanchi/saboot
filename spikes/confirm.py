"""Read back what we heard, then accept only a clear haan or nahi.
heard value → read back two ways ("पौने दो सौ, यानी एक सौ पचहत्तर") → yes: use it | no + new value: read THAT back | no / unclear: ask again | 2 failures: buttons or a person
Never moves on without a clear yes, and a corrected value always needs its own yes."""
import sys
sys.dont_write_bytecode = True
from rules import words, W, amount, consent, N, MUL, FR, FX
NEG = W("नहीं नही नहि ना न no not nope nahi nahin na गलत galat wrong मत mat incorrect")
AGREE = W("हाँ हां हा जी yes haan han ha ji yeah yep सही sahi सहि ठीक theek thik ok okay ओके बिल्कुल बिलकुल bilkul correct right करेक्ट यही yahi")
PAD = W("है hai हैं यह ये वह वो yeh ye that is s it सर sir मैडम madam भाई bhai")
NOTNUM = W("मिनट minute second सेकंड बार baar din दिन")
def values(t):
    """Every number the customer said, as whole amounts. 'एक मिनट' and 'कर दो' are not amounts."""
    out, seg, w = [], [], words(t) + ["."]
    for i, x in enumerate(w):
        if x in N or x in MUL or x in FR or x in FX or x.isdigit(): seg.append(x); continue
        if seg and not (x in NOTNUM) and seg not in ([words("दो")[0]], [words("एक")[0]], ["1"], ["2"]):
            v = amount(" ".join(seg)); out += [v] if v is not None else []
        seg = []
    return out
def date_reply(t, offered, today):
    """Same rules for a date. A bare day number ('nahi, ikatees') keeps the month we read back."""
    from dates import date, MON
    w, said = words(t), date(t, today)
    if said is None and not any(x in MON for x in w):
        day = [n for n in values(t) if 1 <= n <= 31 and n != offered.day]
        if day:
            try: said = offered.replace(day=day[-1])
            except ValueError: return "unclear", None
    if said and said != offered: return "no", said
    if said == offered: w = [x for x in w if not (x in N or x in MON or x.isdigit())]; t = " ".join(w) or "हाँ"
    return reply(t, None)
def reply(t, offered, today=None):
    """→ ('yes'|'no'|'unclear', new value or None). offered is an amount, or a date when today is given."""
    if today: return date_reply(t, offered, today)
    if any(ch.isalpha() and not (ch.isascii() or "\u0900" <= ch <= "\u097f") for ch in t): return "unclear", None     # another script = misheard
    if words(t) in (["yeah"], ["yep"], ["ha"]): return "unclear", None                                               # "ना" and "क्या" were both heard as "Yeah"
    w, new = words(t), [v for v in values(t) if v != offered]
    if new: return "no", new[-1]                       # any different amount means the first one was wrong
    if any(x in NEG for x in w):                        # 'सही है ना' style endings are a question, not an answer
        return ("unclear", None) if any(x in AGREE - W("जी ji") for x in w) else ("no", None)
    if t.strip().endswith("?") or not w: return "unclear", None
    num = [x for x in w if x in N or x in MUL or x in FR or x in FX or x.isdigit() or x in W("रुपये रुपए रूपये rupaye rupees")]
    rest = [x for x in w if x not in num]
    return ("yes", None) if (offered in values(t) or any(x in AGREE for x in rest)) and all(x in AGREE or x in PAD for x in rest) else ("unclear", None)
if __name__ == "__main__":
    import json, os
    sys.stdout.reconfigure(encoding="utf-8")
    from confirm_say import R
    def show(name, rows):
        c = {k: [r for r in rows if r[1] == k] for k in ("yes", "no", "unclear")}
        print(f"\n{name}: verdict right {sum(r[1] == r[3] for r in rows)}/{len(rows)} | WRONG YES {sum(r[3] == 'yes' != r[1] for r in rows)} | clear yes accepted {sum(r[3] == 'yes' for r in c['yes'])}/{len(c['yes'])} | no understood {sum(r[3] == 'no' for r in c['no'])}/{len(c['no'])} | new amount right {sum(r[2] is not None and r[2] == r[4] for r in rows)}/{sum(r[2] is not None for r in rows)}, wrong new amount {sum(r[4] is not None and r[4] != r[2] for r in rows)}")
        for r in rows:
            if (r[1], r[2]) != (r[3], r[4]): print(f"    said {r[0]}  heard {r[5].strip()!r}  want {r[1]},{r[2]} got {r[3]},{r[4]}")
    OFF = 55
    show("typed text (logic only)", [(t, v, a, *reply(t, OFF), t) for t, v, a in R])
    for tag in sys.argv[1:] or ["clips_confirm"]:
        M = json.load(open(f"out/{tag.removesuffix('_hi')}.json", encoding="utf-8"))
        for s in ("deepgram", "assemblyai", "maya-fast", "srota-fast", "nemotron"):
            f = f"out/text_{s}_{tag}.json"
            if os.path.exists(f): X = json.load(open(f, encoding="utf-8")); show(f"{s} [{tag}]", [(m["text"], *R[int(m["id"])][1:], *reply(X[str(m["n"])], OFF), X[str(m["n"])]) for m in M])
