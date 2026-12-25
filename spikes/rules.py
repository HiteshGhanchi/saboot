"""Plain-code checks for the three things a model must not decide alone: consent, danger, and spoken amounts."""
import re, sys, unicodedata
sys.dont_write_bytecode = True
def words(t):
    t = unicodedata.normalize("NFD", t.lower().translate(str.maketrans("०१२३४५६७८९", "0123456789"))); t = re.sub(r"(?<=\d),(?=\d)", "", re.sub("[़ंँ]", "", t))
    return re.findall(r"[\u0900-\u0963]+|[a-z]+|\d+", t)
W = lambda s: {x for x in words(s)}
YES = W("हाँ हां हा जी yes haan han ha ji ok okay ओके ठीक theek thik बिल्कुल बिलकुल bilkul sure done डन सही sahi")
FILL = W("है hai कर कीजिए दीजिए दो 2 do kar kijiye dijiye दे de please प्लीज go ahead it आप aap भेज bhej डाल daal और aur मैडम madam सर sir भाई bhai जी ji refund रिफंड पैसे paise वापस wapas wapis ना na तो to फिर phir")
def consent(t):
    """yes only when every word is agreement or 'do it'. One unknown word is enough to ask again."""
    w = words(t)
    if any(x in W("नहीं नही nahi nahin no मत mat mana मना don dont") for x in w): return "no" if not any(x in YES for x in w[:1]) else "unclear"
    if t.strip().endswith("?") or "..." in t or "…" in t or not w: return "unclear"
    ok = all(x in YES or x in FILL for x in w) and (any(x in YES for x in w) or w[-2:] in ([*map(str, words("कर दो"))], words("कर दीजिए"), words("kar do"), words("कर 2"), words("go ahead")))
    return "yes" if ok and not (w[-1] in W("ना na")) else "unclear"
DANGER = [r"करंट|करेंट|current|shock|शॉक", r"धुआ|धुंआ|धुँआ|dhua|smoke|स्मोक", r"आग (लग|पकड)|aag lag|fire|फायर|जल गय|jal gay|जला|burn", r"(हाथ|haath|hand|उंगली|पैर|finger).{0,12}(कट|kat|cut|जल|jal|चोट)", r"चोट|chot|खून|khoon|blood|injur|hospital|अस्पताल|हॉस्पिटल", r"blast|ब्लास्ट|फट गय|phat gay|विस्फोट|explod"]
def danger(t): t = re.sub("[़ंँ]", "", unicodedata.normalize("NFD", t.lower())); return any(re.search(re.sub("[़ंँ]", "", unicodedata.normalize("NFD", p)), t) for p in DANGER)
U = "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सतासी अठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे".split()
N = {words(w)[0]: i for i, w in enumerate(U)}; N.update({words(k)[0]: v for k, v in {"ज़ीरो": 0, "छः": 6, "निन्यानबे": 99, "पन्द्रह": 15, "नब्बे": 90, "पांच": 5}.items()})
MUL = {words(k)[0]: v for k, v in {"सौ": 100, "हज़ार": 1000, "लाख": 100000, "sau": 100, "hazaar": 1000, "hundred": 100, "thousand": 1000}.items()}; FR = {words(k)[0]: v for k, v in {"साढ़े": .5, "सवा": .25, "पौने": -.25}.items()}; FX = {words(k)[0]: v for k, v in {"डेढ़": 1.5, "ढाई": 2.5}.items()}
def amount(t):
    """First spoken amount. Handles 'पौने दो सौ', and the half-converted 'पौने 200' that speech services produce."""
    tot, cur, fr, seen = 0, None, 0, False
    for w in words(t):
        if w in FR: fr = FR[w]; seen = True
        elif w in FX: cur = FX[w]; seen = True
        elif w in N or w.isdigit():
            v = int(w) if w.isdigit() else N[w]
            if fr and w.isdigit() and v >= 100 and v % 100 == 0: m = 1000 if v % 1000 == 0 else 100; v = v + fr*m; fr = 0; tot += v; seen = True; continue
            cur = v + fr; fr = 0; seen = True
        elif w in MUL: tot += (cur if cur is not None else 1 + fr)*MUL[w]; cur = None; fr = 0; seen = True
        elif seen: break
    v = tot + (cur or 0); return int(v) if seen and v == int(v) else None
