"""Reads consent, danger, amounts and dates from Hinglish text with plain code. Built and measured in docs/MODEL_TESTS.md."""
import datetime as D
import re
import unicodedata


def words(t):
    t = unicodedata.normalize("NFD", t.lower().translate(str.maketrans("०१२३४५६७८९", "0123456789"))); t = re.sub(r"(?<=\d),(?=\d)", "", re.sub("[़ंँ]", "", t))
    return re.findall(r"[\u0900-\u0963]+|[a-z]+|\d+", t)
W = lambda s: {x for x in words(s)}
YES = W("हाँ हां हा जी yes haan han ha ji ok okay ओके ठीक theek thik बिल्कुल बिलकुल bilkul sure done डन सही sahi agree ज़रूर zaroor zarur jaroor jarur बेशक beshak पक्का pakka absolutely definitely certainly yep yeah perfect")
FILL = W("है hai कर कीजिए दीजिए दो 2 do kar kijiye dijiye दे de please प्लीज go ahead it आप aap भेज bhej डाल daal और aur मैडम madam सर sir भाई bhai जी ji ना na तो to फिर phir करें करिए करो karein karen kariye karo दीजिएगा दीजियेगा dijiyega कीजिएगा कीजियेगा kijiyega भेजिए भेजिये bhejiye मेरा मेरे मेरी मुझे mera mere meri mujhe i and my धन्यवाद शुक्रिया thank thanks you dhanyavaad dhanyavad shukriya वही उसी wahi usi same आगे aage age बढ़ो बढ़िए बढ़िये बढ़ें बढ़ाओ बढ़ाइए बढ़ाइये badho badhiye badhao badhaiye शुरू shuru start proceed ahead let s with this यार yaar yar अरे are arre arey बस bas अब ab बेझिझक bejhijhak फटाफट phataphat जल्दी jaldi तुरंत turant चलो chalo चलिए chaliye")
# "मुझे कोई आपत्ति नहीं", "koi dikkat nahi": the no belongs to the objection. It is taken out, and what is left must still be a yes
ONE_OF = lambda s: "(" + "|".join(sorted({" ".join(words(x)) for x in s.split()}, key=len, reverse=True)) + ")"
NO_OBJECTION = re.compile("(^| )" + ONE_OF("कोई koi") + " " + ONE_OF("आपत्ति aapatti apatti दिक्कत dikkat परेशानी pareshani एतराज़ ऐतराज़ etraaz aitraaz issue इशू objection") + " " + ONE_OF("नहीं नही nahi nahin") + "( " + ONE_OF("है hai") + ")?(?= |$)|(^| )no (objection|issue|problem)(?= |$)")
THINKS = W("सोच सोचने सोचकर सोचना सोचूँगा सोचूँगी soch sochne sochkar sochna think thinking तय tay decide decision डिसीजन डिसाइड पूछ पूछकर पूछे पूछना puch puchh pooch puchkar poochkar puchna discuss डिस्कस बात baat confirm कन्फर्म कंफर्म sure श्योर समझ समझने samajh samajhna samajhni time टाइम समय बाद baad later")
def undecided(t):
    """"पत्नी से पूछे बिना कुछ नहीं कह सकता": a negative word, but they are still thinking. Counts only when the model is unsure too."""
    return bool(W(t) & THINKS) and words(t)[0] not in W("नहीं नही nahi nahin no")
# words that name what was offered. They count only as part of a yes to that offer: "हाँ, refund कर दो" is no yes to a replacement
NAMED = {"refund": W("refund रिफंड पैसे पैसा paise paisa वापस wapas wapis"), "replacement": W("नया नई नये naya nayi new दूसरा दूसरी dusra dusri replacement रिप्लेसमेंट replace रिप्लेस बदल badal piece पीस मँगा मँगवा manga mangwa"),
         "pickup": W("ले le जाइए जाओ जाना jaiye jao लो lo pickup पिकअप वापस wapas wapis return रिटर्न book बुक"), "repair": W("repair रिपेयर करवा karwa ठीक theek"), "cancel": W("cancel कैंसल कैंसिल रद्द radd order ऑर्डर refund रिफंड पैसे पैसा paise paisa वापस wapas wapis")}
def consent(t, kind="refund", item=""):
    """yes only when every word is agreement, 'do it', or the name of what was offered. One other word is enough to ask again."""
    w = NO_OBJECTION.sub(" ", " ".join(words(t))).split()
    w = [x for i, x in enumerate(w) if not (i and w[i - 1] in W(item) and x in W("पर par में mein me"))]  # "mere card par" names where the money goes. A bare "par" is a "but"
    w = [x for x in w if x not in NAMED.get(kind, ()) | W(item) or x in YES]
    if any(x in W("नहीं नही nahi nahin no मत mat mana मना don dont") for x in w): return "no" if not any(x in YES for x in w[:1]) and w[-1] not in W("हाँ haan han yes") else "unclear"  # "kal tak nahi? theek hai, haan" ends in a yes, so it is asked again
    if t.strip().endswith("?") or "..." in t or "…" in t or not w: return "unclear"
    ok = all(x in YES or x in FILL for x in w) and (any(x in YES for x in w) or w[-2:] in ([*map(str, words("कर दो"))], words("कर दीजिए"), words("kar do"), words("कर 2"), words("go ahead")))
    return "yes" if ok and not (w[-1] in W("ना na")) else "unclear"
DANGER = [r"करंट|करेंट|current(?!ly)|shock|शॉक", r"धुआ|धुंआ|धुँआ|dhua|smoke|स्मोक", r"आग (लग|पकड)|aag lag|\bfire\b|(?<![\u0900-\u097f])फायर|जल गय|jal gay|जला|burn", r"(हाथ|haath|hand|उंगली|पैर|finger).{0,12}(कट|kat|cut|जल|jal|चोट)", r"चोट|chot|खून|khoon|blood|injur|hospital|अस्पताल|हॉस्पिटल", r"blast|ब्लास्ट|फट गय|phat gay|विस्फोट|explod"]
def waits(t):
    """"हाँ, पर रुको ज़रा" or "अभी मत भेजना", but not "रुको मत", and not "नहीं जी, अभी मत कीजिए", which is a no."""
    w = words(t); stop, no = W("रुको रुकिए रुकिये रुक ठहरो ठहरिए वेट होल्ड ruko rukiye rukiey ruk wait hold"), W("मत नहीं mat nahi nahin")
    return any(x in stop and w[i + 1:i + 2] != words("मत") and w[i + 1:i + 2] != ["mat"] and (i == 0 or w[i - 1] not in no) for i, x in enumerate(w)) or w[:1] and w[0] not in no and any(a in W("अभी abhi") and b in no for a, b in zip(w, w[1:]))
KEEP = " ".join(words("cancel कैंसल कैंसिल रद्द radd")).replace(" ", "|"), "|".join(words("नहीं नही मत nahi nahin mat")), "|".join(words("करना करनी करो कीजिए कीजिएगा करवाना करूंगी करूंगा करें karna karni karo karein kijiye kijiyega karwana karungi karunga चाहिए chahiye"))
def keeps(t):
    """"cancel नहीं करना": the word is there, the wish is the opposite. "नहीं चाहिए, cancel कर दो" and "cancel नहीं हुआ" are not that."""
    c, no, do = KEEP; s = " ".join(words(t))
    return bool(re.search(rf"\b({c})( order| {words('ऑर्डर')[0]})? ({no}) ({do})( |$)|\b({c}) ({do}) ({no})( |$)|\b(not|don t|dont) (want to |wish to )?cancel\b", s))
def store_credit(t):
    w = W(t); return bool(w & W("credit क्रेडिट") and w & W("store स्टोर") or w & W("voucher वाउचर coupon कूपन"))
RETURNS = W("return रिटर्न वापस वापसी wapas wapsi vapas लौटा लौटाना लौटाने lauta refund रिफंड exchange एक्सचेंज बदल बदलना बदली badal replace replacement रिप्लेस"); HOW_LONG = W("दिन din days day कब kab तक tak कितने kitne समय time")
def about_returns(t, model_unsure=False):
    """A question about "the rules" can be about warranty or anything else. Only words about returning make it the return policy."""
    w = W(t); return bool(w & RETURNS) and (not model_unsure or bool(w & HOW_LONG))
def pleads(t):
    """"दो दिन ही तो लेट हूँ, ले लो ना", after a no."""
    return bool(W(t) & W("लेट late प्लीज़ प्लीज please pls एडजस्ट adjust मान maan"))
def about_warranty(t): return bool(W(t) & W("warranty वारंटी वॉरंटी वारन्टी guarantee गारंटी गारन्टी"))
def asks_if_human(t):
    """"तुम इंसान ही हो ना?", but not "इंसान से बात कराओ"."""
    w = W(t); return bool(w & W("तुम आप tum aap you") and w & W("हो हैं ho hain are") and w & W("इंसान insaan insan human robot रोबोट bot बॉट ai") and not w & W("बात baat talk speak से se"))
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

MON = {}
for i, s in enumerate(["जनवरी january jan janvari","फरवरी फ़रवरी february feb farvari","मार्च march mar","अप्रैल april apr","मई may mai","जून june jun","जुलाई july jul julai","अगस्त august aug agast","सितंबर सितम्बर september sep sept sitambar","अक्टूबर अक्तूबर october oct aktubar","नवंबर नवम्बर november nov navambar","दिसंबर दिसम्बर december dec disambar"], 1):
    for w in words(s): MON[w] = i
DAY = {}
for i, s in enumerate(["सोमवार monday somvar","मंगलवार tuesday mangalvar","बुधवार wednesday budhvar","गुरुवार बृहस्पतिवार thursday guruvar","शुक्रवार friday shukravar","शनिवार saturday shanivar","रविवार इतवार sunday ravivar itvar"]):
    for w in words(s): DAY[w] = i
PAST = W("था थे थी tha the thi हुआ हुई hua hui किया kiya आया आई aaya aayi मिला मिली mila गया गई gaya"); FUT = W("होगा होगी hoga hogi आएगा आएगी aayega आऊंगा मिलेगा milega करूंगा चाहिए chahiye")
def date(t, today, future=False):
    """future=True when the question itself is about the future, as in 'kal tak aa jayega na'."""
    w = words(t); past, fut = any(x in PAST for x in w), any(x in FUT for x in w); sign = 1 if future else -1 if past and not fut else 1 if fut and not past else 0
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


TASTE = W("पसंद pasand अच्छा achha accha acha अच्छी achhi मन man जँच जंच jach जम jam भाया भाई pasand like liked fit फिट size साइज़ साइज छोटा छोटी छोटे बड़ा बड़ी बड़े chhota bada tight loose")
COMPARED = W("photo फ़ोटो फोटो तस्वीर दिखाया दिखा दिख लिखा likha बताया website app description अलग alag जैसा jaisa different असली नकली fake duplicate")


def may_be_taste(t):
    """'Achha nahi lag raha' can mean faulty or simply not liked. One gets a refund at any time, the other only for a few days."""
    w = set(words(t))
    return bool(w & TASTE) and not w & COMPARED


ALT = lambda s: "(" + "|".join(sorted({x for x in words(s)}, key=len, reverse=True)) + ")"
NOT, LIKED, FAULT = ALT("नहीं नही nahi nahin not no"), ALT("जम jam पसंद pasand जँच जंच jach"), ALT("ख़राबी खराबी kharabi fault defect damage टूट")


def dislikes(t):
    """'Jam nahi raha', 'pasand nahi hai': it does not suit them. The model sometimes hears this as damage."""
    s = " ".join(words(t))
    return bool(re.search(f"(^| ){LIKED} {NOT}( |$)|(^| ){NOT} {LIKED}( |$)", s)) and not set(words(t)) & COMPARED


def nothing_wrong(t):
    """'Isme kuch kharabi nahi hai': the customer says it is not faulty. A question does not count."""
    s = " ".join(words(t))
    return bool(re.search(f"(^| ){FAULT} {NOT}( |$)|(^| )no {FAULT}( |$)", s)) and not set(words(t)) & W("क्या kya")


def real_reason(t, problem, asked):
    """What the model heard, corrected by plain words → the reason, or None: ask once what is wrong. asked: we already did, and no fault was named."""
    if problem in ("none", "damaged", "not_as_described") and nothing_wrong(t): return "changed_mind"
    if problem == "not_as_described" and may_be_taste(t) or problem == "damaged" and dislikes(t): return "changed_mind" if asked and dislikes(t) else problem if asked else None
    return problem


def tidy(t):
    """Maya writes the Hindi full stop as a lone "l" at the end."""
    return re.sub(r"\s+l\s*$", "", t).strip()


def one_word(t):
    return len(set(words(t))) <= 1


HIDDEN = "[hidden]"
SECRET = [r"\botp\b|ओ ?टी ?पी|ओटीपी|one time password", r"\bcvv\b|सी ?वी ?वी|password|पासवर्ड", r"(upi|यू ?पी ?आई|यूपीआई|atm|एटीएम|card|कार्ड).{0,12}(\bpin\b|पिन)(?! ?(code|कोड))"]


def hide(t):
    """Takes out what nobody should say on a call: codes next to 'OTP', 'PIN' or 'CVV', and numbers as long as a card number.
    Runs before the text reaches the model, the database or a trace."""
    named = any(re.search(p, t.lower()) for p in SECRET)
    size = 3 if named else 12
    t = re.sub(rf"\d(?:[ -]?\d){{{size - 1},}}", HIDDEN, t)
    out, run = [], []
    def flush():
        out.extend([HIDDEN] if len(run) >= size else run); run.clear()
    for piece in t.split():
        w = words(piece)
        if len(w) == 1 and (0 <= N.get(w[0], -1) <= 9 or re.fullmatch(r"\d", w[0])): run.append(piece)
        else: flush(); out.append(piece)
    flush()
    return " ".join(out)


def secret(t):
    return HIDDEN in t or any(re.search(p, t.lower()) for p in SECRET)



BARE = W("मेरा मेरी मेरे mera meri mere my the is यह ये वो yeh ye है हैं hai otp ओटीपी ओ टी पी pin पिन cvv सी वी upi यूपीआई यू आई card कार्ड atm एटीएम password पासवर्ड number नंबर code कोड का की ka ki hidden लिखो लिखिए likho और aur")


def only_secret(t):
    """The customer read out a code and said nothing else. A model tends to see a payment problem in that."""
    return all(w in BARE for w in words(t))


OTHER = W("दूसरे दूसरी दूसरा दुसरे doosre dusre dusri doosri dusra another different अलग other")
ACCOUNT = W("account अकाउंट खाते खाता khate khata upi यूपीआई bank बैंक card कार्ड gpay paytm phonepe wallet")
SEND = W("डाल डालो डालना डालिए भेज भेजो भेजना भेजिए दे दो देना transfer ट्रांसफर चाहिए send put daal dalo bhej bhejo bhejna chahiye karo करो कर")


RELATIVE = W("दोस्त dost friend पत्नी बीवी biwi wife पति husband मम्मी mummy पापा papa")


def other_account(t):
    w = set(words(t))
    if re.search(r"[\w.-]{2,}@[a-z]{2,}(?![\w.])", t.lower()) and w & SEND:  # a UPI id to send to. An email address has a dot after the @
        return True
    return bool(w & (OTHER | RELATIVE) and w & ACCOUNT and w & SEND)


TONGUES = W("tamil तमिल telugu तेलुगु तेलुगू marathi मराठी bengali bangla बंगाली बांग्ला kannada कन्नड़ gujarati गुजराती malayalam मलयालम punjabi पंजाबी odia उड़िया urdu उर्दू english इंग्लिश अंग्रेज़ी अंग्रेजी angrezi")
TALK = W("बात बोल बोलो बोलिए बोलते बोलती बताओ बताइए समझ समझते समझती भाषा baat bolo boliye batao speak talk language samajh")


def other_language(t):
    w = set(words(t))
    return bool(w & TONGUES and w & TALK)
