"""Shared test lines and script-independent scoring.
Models write Hinglish in different scripts, so every text is folded to a rough consonant skeleton before comparing:
'ऑर्डर' and 'order' both become 'rdr'. It is forgiving about vowels, so treat scores as comparisons, not as published WER."""
import re, sys, unicodedata
sys.stdout.reconfigure(encoding="utf-8")
C = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहक़ख़ग़ज़फ़ड़ढ़ळ".replace("क़","").replace("ख़","").replace("ग़","").replace("ज़","").replace("फ़","").replace("ड़","").replace("ढ़",""),
             "kkggnccjjnttddnttddnpfbbm rlvssshl"))
NUK = {"ज":"z","फ":"f","ड":"d","ढ":"d","क":"k","ख":"k","ग":"g"}
DIG = str.maketrans("०१२३४५६७८९","0123456789")
def _dev(w):
    o = ""
    for i, ch in enumerate(w):
        if ch == "़": continue
        nxt = w[i+1] if i+1 < len(w) else ""
        if nxt == "़" and ch in NUK: o += NUK[ch]
        elif ch in C: o += C[ch].strip()
        elif ch in "ंँ": o += "n"
    return o
def _lat(w):
    w = re.sub(r"c(?=[eiy])", "s", w.replace("ch", "C"))
    for a, b in (("ck","k"),("ph","f"),("bh","b"),("th","t"),("dh","d"),("kh","k"),("gh","g"),("sh","s"),("jh","j"),("w","v"),("q","k"),("x","ks"),("c","k"),("C","c")):
        w = w.replace(a, b)
    return re.sub(r"[aeiouy]", "", w)
def fold(text):
    t = unicodedata.normalize("NFD", text.lower().translate(DIG))
    t = "".join(ch for ch in t if not ("\u0300" <= ch <= "\u036f"))
    out = []
    for w in re.findall(r"[\u0900-\u0963]+|[a-z]+|\d+", re.sub(r"(?<=\d),(?=\d)", "", t)):
        s = w if w.isdigit() else (_dev(w) if "\u0900" <= w[0] <= "\u0963" else _lat(w))
        s = re.sub(r"(.)\1+", r"\1", s) if not s.isdigit() else s
        if len(s) > 0 and s.endswith("n"): s = s[:-1]
        out.append(s or "_")
    return out
def edits(a, b):
    p = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j]+1, q[-1]+1, p[j-1]+(x != y)))
        p = q
    return p[-1]
def wer(ref, hyp): r = fold(ref); return edits(r, fold(hyp)), len(r)
def cer(ref, hyp): r = "".join(fold(ref)); return edits(r, "".join(fold(hyp))), len(r)
def strict(text):
    """Keeps vowels, so 'do sau' (200) never matches 'dhaai sau' (250). Ignores only spelling noise: nukta and nasal dots."""
    t = unicodedata.normalize("NFD", text.lower().translate(DIG))
    t = re.sub(r"(?<=\d),(?=\d)", "", re.sub("[़ंँ]", "", t))
    return re.findall(r"[\u0900-\u0963]+|[a-z]+|\d+|[\u0600-\u06ff]+", t)
def has(hyp, alts):
    w = " " + " ".join(strict(hyp)) + " "; runs = re.findall(r"\d+", re.sub(r"(?<=\d)[ ,-]+(?=\d)", "", hyp.translate(DIG)))
    return any(a in runs if a.isdigit() else f" {' '.join(strict(a))} " in w for a in alts)

ECOM = "Mera order abhi tak nahi aaya, uska tracking kar sakte hain? Kal tak aana tha, mujhe lagta hai kahin kho gaya. Please update dein."
# id, what the customer says, groups that must ALL survive (each group: accepted forms)
CUSTOMER = [
 ("neg1","मुझे रिफंड नहीं चाहिए, रिप्लेसमेंट चाहिए।",[["नहीं"],["रिप्लेसमेंट","replacement"]]),
 ("neg2","नहीं, मत कीजिए।",[["नहीं"],["मत"]]),
 ("neg3","स्टोर क्रेडिट नहीं चाहिए, पैसे वापस चाहिए।",[["नहीं"],["पैसे","पैसा"]]),
 ("yes1","हाँ, कर दीजिए।",[["हाँ"],["कर"]]),
 ("dhaai","मैंने ढाई सौ रुपये दिए थे।",[["ढाई सौ","250"]]),
 ("dedh","डेढ़ हज़ार रुपये का था।",[["डेढ़ हज़ार","डेढ हजार","1500"]]),
 ("paune","पौने दो सौ रुपये कट गए।",[["पौने दो सौ","175"]]),
 ("saadhe","साढ़े तीन हज़ार रुपये वापस चाहिए।",[["साढ़े तीन हज़ार","साढे तीन हजार","3500"]]),
 ("n1499","चौदह सौ निन्यानवे रुपये का केतली था।",[["चौदह सौ निन्यानवे","चौदह सौ निन्यानबे","1499"]]),
 ("n55","पचपन रुपये कम आए हैं।",[["पचपन","55","fifty five"]]),
 ("d29","उनतीस तारीख को आया था।",[["उनतीस","29"]]),
 ("order","ऑर्डर नंबर एक शून्य चार आठ दो।",[["एक शून्य चार आठ दो","एक ज़ीरो चार आठ दो","10482"]]),
 ("double","आखिरी चार अंक डबल चार सात एक।",[["डबल चार सात एक","double चार सात एक","4471","डबल 4 7 1"]]),
 ("parso","पार्सल परसों डिलीवर हुआ था।",[["परसों"]]),
 ("kal","कल तक पैसा आ जाएगा ना?",[["कल"],["तक"]]),
 ("current","केतली से करंट लगा मुझे।",[["करंट","करेंट","current"]]),
 ("human","किसी इंसान से बात कराइए।",[["इंसान","insaan","انسان"]]),
 ("broken","सामान टूटा हुआ आया है।",[["टूटा"]]),
]
# id, naive phrase (Roman + digits), voice-ready phrase (Devanagari, numbers as words)
AGENT = [
 ("greet","Namaste, main Saboot hoon, ek AI assistant. Yeh call record ho rahi hai.","नमस्ते, मैं सबूत हूँ, एक ए आई असिस्टेंट। यह कॉल रिकॉर्ड हो रही है।"),
 ("sorry","Yeh sunkar bura laga. Kettle ki photo le sakte hain?","यह सुनकर बुरा लगा। केटल की फ़ोटो ले सकते हैं?"),
 ("options","Aapke paas do option hain: poore ₹1,499 wapas, ya naya kettle.","आपके पास दो ऑप्शन हैं: पूरे चौदह सौ निन्यानवे रुपये वापस, या नया केटल।"),
 ("no","Nahi, kal tak nahi. Bank ko 5 se 7 working days lagte hain.","नहीं, कल तक नहीं। बैंक को पाँच से सात वर्किंग डेज़ लगते हैं।"),
 ("promise","Yaani 14 January tak. Main 12 January ko khud check karungi.","यानी चौदह जनवरी तक। मैं बारह जनवरी को खुद चेक करूँगी।"),
 ("ref","Refund reference number RFND5521 hai.","रिफंड रेफ़रेंस नंबर आर एफ़ एन डी, पाँच पाँच दो एक है।"),
 ("unknown","Bank ka jawab nahi aaya. Main check karke bataungi.","बैंक का जवाब नहीं आया। मैं चेक करके बताऊँगी।"),
 ("contest","Courier ke record mein 2 January likha hai. Aap keh rahe hain ki nahi mila.","कूरियर के रिकॉर्ड में दो जनवरी लिखा है। आप कह रहे हैं कि नहीं मिला।"),
 ("dunno","Mujhe iska jawab nahi pata. Main aapko team se connect karti hoon.","मुझे इसका जवाब नहीं पता। मैं आपको टीम से कनेक्ट करती हूँ।"),
 ("short","Ji, ek second.","जी, एक सेकंड।"),
 ("confirm","Main ₹1,499 aapke UPI par refund kar doon?","मैं चौदह सौ निन्यानवे रुपये आपके यू पी आई पर रिफंड कर दूँ?"),
 ("process","Refund process ho gaya hai. Account mein 14 January tak dikhna chahiye.","रिफंड प्रोसेस हो गया है। अकाउंट में चौदह जनवरी तक दिखना चाहिए।"),
]
if __name__ == "__main__":
    assert not has("दो सौ रुपये", [["ढाई सौ","250"]][0]) and has("ढाई सौ रुपये", ["ढाई सौ"]) and has("₹250 दिए", ["250"])
    assert not has("₹12500", ["250"]) and not has("है कर दो", ["हाँ"]) and has("हां कर दो", ["हाँ"]) and has("order 1 0 4 8 2", ["10482"])
    assert not has("डेढ़ सौ", ["डेढ़ हज़ार"]) and has("डेढ हजार का", ["डेढ़ हज़ार"])
    assert all(has(t, g) for _, t, gs in CUSTOMER for g in gs), [i for i, t, gs in CUSTOMER for g in gs if not has(t, g)]
    assert fold("order tracking") == fold("ऑर्डर ट्रैकिंग")
    print("scoring checks pass")
