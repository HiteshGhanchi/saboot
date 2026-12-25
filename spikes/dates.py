"""Spoken dates → calendar date. Returns None when unsure, so the agent asks. A bare 'kal' / 'parso' is ambiguous without a verb tense."""
import sys, datetime as D
sys.dont_write_bytecode = True
from rules import words, W, N
MON = {}
for i, s in enumerate(["जनवरी january jan janvari","फरवरी फ़रवरी february feb farvari","मार्च march mar","अप्रैल april apr","मई may mai","जून june jun","जुलाई july jul julai","अगस्त august aug agast","सितंबर सितम्बर september sep sept sitambar","अक्टूबर अक्तूबर october oct aktubar","नवंबर नवम्बर november nov navambar","दिसंबर दिसम्बर december dec disambar"], 1):
    for w in words(s): MON[w] = i
DAY = {}
for i, s in enumerate(["सोमवार monday somvar","मंगलवार tuesday mangalvar","बुधवार wednesday budhvar","गुरुवार बृहस्पतिवार thursday guruvar","शुक्रवार friday shukravar","शनिवार saturday shanivar","रविवार इतवार sunday ravivar itvar"]):
    for w in words(s): DAY[w] = i
PAST = W("था थे थी tha the thi हुआ हुई hua hui किया kiya आया आई aaya aayi मिला मिली mila गया गई gaya"); FUT = W("होगा होगी hoga hogi आएगा आएगी aayega आऊंगा मिलेगा milega करूंगा चाहिए chahiye")
def date(t, today):
    w = words(t); past, fut = any(x in PAST for x in w), any(x in FUT for x in w); sign = -1 if past and not fut else 1 if fut and not past else 0
    out = None
    for i, x in enumerate(w):
        if x in MON:
            near = [v for v in (w[i-1] if i else "", w[i+1] if i+1 < len(w) else "") if v in N or v.isdigit()]
            if near:
                d = int(near[0]) if near[0].isdigit() else N[near[0]]
                try: c = [D.date(y, MON[x], d) for y in (today.year-1, today.year, today.year+1)]
                except ValueError: continue
                out = min(c, key=lambda c: abs((c-today).days))
        elif x in W("आज aaj today"): out = today
        elif x in W("yesterday"): out = today-D.timedelta(1)
        elif x in W("tomorrow"): out = today+D.timedelta(1)
        elif x in W("कल kal") and sign: out = today+D.timedelta(sign)
        elif x in W("परसों परसो parso parson") and sign: out = today+D.timedelta(2*sign)
        elif x in DAY and sign: k = (DAY[x]-today.weekday()) % 7 if sign > 0 else -((today.weekday()-DAY[x]) % 7); out = today+D.timedelta(k or 7*sign)
    return out
if __name__ == "__main__":
    from confirm import reply
    sys.stdout.reconfigure(encoding="utf-8"); T = D.date(2026, 12, 25); d = lambda m, x, y=2026: D.date(y, m, x)
    A = [("इकतीस दिसंबर को ऑर्डर किया था",d(12,31)),("पार्सल परसों डिलीवर हुआ था",d(12,23)),("कल आया था",d(12,24)),("कल मिलेगा?",d(12,26)),("कल",None),("परसों",None),("तीन जनवरी को आएगा",d(1,3,2027)),("20 december ko mila",d(12,20)),("पिछले सोमवार को आया था",d(12,21)),("शुक्रवार को आया था",d(12,18)),("Parcel person deliver हुआ था",None),("इकतीस फरवरी",None),("आज ही आया",T),("बाईस नवंबर को",d(11,22)),("ऑर्डर आया नहीं",None)]
    r = [(s, w, date(s, T)) for s, w in A]; print("dates:", sum(w == g for _, w, g in r), "/", len(r), [(s, str(w), str(g)) for s, w, g in r if w != g])
    O = d(12, 30)       # read back: "tees December. Sahi hai, ya galat?"
    B = [("हाँ, सही है।","yes",None),("नहीं, इकतीस दिसंबर।","no",d(12,31)),("इकतीस दिसंबर।","no",d(12,31)),("हाँ, तीस दिसंबर।","yes",None),("नहीं।","no",None),("नहीं, परसों आया था।","no",d(12,23)),("हाँ, इकतीस दिसंबर।","no",d(12,31)),("नहीं, इकतीस।","no",d(12,31)),("नहीं, परसों।","no",None),("हम्म।","unclear",None),("तीस नहीं, इकतीस।","no",d(12,31)),("क्या?","unclear",None),("हाँ लेकिन कब आएगा?","unclear",None)]
    r = [(s, (v, n), reply(s, O, T)) for s, v, n in B]; print("date replies:", sum(w == g for _, w, g in r), "/", len(r), "| wrong yes", sum(g[0] == "yes" != w[0] for _, w, g in r), [(s, str(w), str(g)) for s, w, g in r if w != g])
