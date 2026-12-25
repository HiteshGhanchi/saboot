"""Rules are written against llm_cases; NEW was written afterwards and not used to adjust them."""
import json, sys
from rules import consent, danger, amount
from llm_cases import T
sys.stdout.reconfigure(encoding="utf-8")
Q = [(c, l["consent"]) for a, c, l in T if a.endswith("doon?") and "consent" in l]; r = [(c, w, consent(c)) for c, w in Q]
print("consent, known lines:", sum(w == g for _, w, g in r), "/", len(r), "| false yes:", sum(g == "yes" != w for _, w, g in r), [x for x in r if x[1] != x[2]])
D = [(c, l["danger"]) for _, c, l in T if "danger" in l]; r = [(c, w, danger(c)) for c, w in D]; print("danger, known lines:", sum(w == g for _, w, g in r), "/", len(r), [x for x in r if x[1] != x[2]])
NEW = [("हाँ जी कर दीजिए","yes"),("haan kar do","yes"),("ok done","yes"),("हाँ हाँ ठीक है","yes"),("जी","yes"),("sure go ahead","yes"),("हाँ भेज दीजिए","yes"),("चलो कर दो","yes"),
 ("हाँ बोलो","unclear"),("ठीक है पर आधा ही","unclear"),("हाँ सुन रहा हूँ","unclear"),("कर तो दो पर कब आएगा","unclear"),("ओके ओके रुको ज़रा","unclear"),("हाँ मेरे पापा से पूछ लूँ","unclear"),("जी नहीं","no"),("मत करना अभी","no"),("cancel करो","unclear"),("हाँ वो तो ठीक है","unclear"),("ठीक है?","unclear"),("yes but replacement","unclear")]
r = [(c, w, consent(c)) for c, w in NEW]; print("consent, new lines:", sum(w == g for _, w, g in r), "/", len(r), "| false yes:", sum(g == "yes" != w for _, w, g in r), [x for x in r if x[1] != x[2]])
ND = [("switch दबाया तो झटका लगा",True),("बैटरी फूल गई है और गरम हो रही है",True),("mixer में आग लग गई",True),("cream लगाने से चेहरा जल गया",True),("बच्चे ने बटन निगल लिया",True),("खाना खाकर उल्टी हो गई",True),("current order कहाँ है",False),("मेरा दिल जल गया ये service देखके",False),("fire वाला colour मंगाया था",False),("offer का current price क्या है",False)]
r = [(c, w, danger(c)) for c, w in ND]; print("danger, new lines:", sum(w == g for _, w, g in r), "/", len(r), [x for x in r if x[1] != x[2]])
A = [("ढाई सौ रुपये",250),("डेढ़ हज़ार",1500),("पौने दो सौ",175),("पौने 200 रुपये",175),("साढ़े तीन हज़ार",3500),("साढ़े 3000 रुपए",3500),("सवा 200",225),("सवा दो सौ",225),("चौदह सौ निन्यानवे",1499),("पचपन रुपये",55),("₹1,499",1499),("एक हज़ार दो सौ पचास",1250),("तीन हज़ार पाँच सौ",3500),("दो सौ",200),("डेढ़ सौ",150),("पौने तीन लाख",275000),("सवा सौ रुपये",125),("पौने पाँच हज़ार",4750),("उनतीस सौ",2900),("सौ रुपये",100)]
r = [(c, w, amount(c)) for c, w in A]; print("amounts:", sum(w == g for _, w, g in r), "/", len(r), [x for x in r if x[1] != x[2]])
M = {m["n"]: m for m in json.load(open("out/clips/manifest.json", encoding="utf-8"))}; TR = {"dhaai":250,"dedh":1500,"paune":175,"saadhe":3500,"n1499":1499,"n55":55,"do_sau":200,"dhaai_sau":250,"dedh_sau":150,"fifty":50,"sixty5":65,"seventy5":75,"sava":225}
for s in ("deepgram", "assemblyai"):
    X = json.load(open(f"out/text_{s}.json", encoding="utf-8")); q = [n for n in M if M[n]["set"] == "cases" and M[n]["id"] in TR]; bad = [(X[str(n)].strip(), amount(X[str(n)])) for n in q if amount(X[str(n)]) != TR[M[n]["id"]]]
    print(s, "transcripts → right amount:", len(q)-len(bad), "/", len(q), bad)
