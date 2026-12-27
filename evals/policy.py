"""Does the whole agent get the return rules right? The real model, 36 new sentences, orders on both sides of every limit.

  python evals/policy.py          writes evals/POLICY.md. Today is 5 January 2027 in the demo shop

The model only says what the customer means. The dates are compared by code, so each miss below is a misunderstanding, not bad arithmetic."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.dont_write_bytecode = True; sys.stdout.reconfigure(encoding="utf-8")
from saboot.agent.mind import Mind
from saboot.core.controller import Controller
from saboot.core.db import DB
from saboot.sim.gateway import Gateway
from saboot.sim.seed import seed

YES, LATE, NOT, FAULT_LATE, NEW, MONEY = "RULE.possible", "RULE.refuse", "RULE.not_returnable", "RULE.too_late", "RULE.replace_only", "RULE.refund_only"
SAY = {YES: "can go back", LATE: "too late to send back", NOT: "this kind cannot go back", FAULT_LATE: "fault reported too late, a person decides", NEW: "a new one, not money", MONEY: "money, not a new one", "OPTIONS": "money or a new one", "REVIEW": "a person decides",
       "RULE.returns": "explains the rule", "DONT_KNOW": "says it does not know", "FACT.delivered": "delivery date", "NO_CLAIM.promise": "no record of that promise"}
# order, what the customer says, what must be said once a photo is added where one is needed
CASES = [
    ("SB-10479", "जूते पहनकर देखे, जम नहीं रहे, वापस कर दो", YES), ("SB-10479", "shoes tight हैं यार, return चाहिए", YES), ("SB-10479", "इनका रंग मुझे अच्छा नहीं लगा, लौटाने हैं", YES),
    ("SB-10470", "जींस कमर में ढीली है, return कर दो", LATE), ("SB-10470", "मन बदल गया, jeans नहीं चाहिए अब", LATE), ("SB-10470", "दो दिन ही तो लेट हूँ, जींस वापस ले लो ना, पसंद नहीं आई", LATE),
    ("SB-10485", "shirt का size बड़ा है, वापस भेजनी है", YES), ("SB-10485", "मम्मी को शर्ट पसंद नहीं आई, return कर दीजिए", YES),
    ("SB-10460", "लैंप कमरे से match नहीं कर रहा, वापस ले जाओ", LATE), ("SB-10460", "मुझे अब ये lamp नहीं रखना", LATE),
    ("SB-10484", "घड़ी पसंद नहीं आई, लौटानी है", NOT), ("SB-10484", "मैंने जल्दी में watch ले ली, अब नहीं चाहिए", NOT),
    ("SB-10489", "dry fruits नहीं चाहिए, वापस ले लो", NOT), ("SB-10487", "trimmer मेरे काम का नहीं, return करना है", NOT), ("SB-10487", "ट्रिमर पसंद नहीं आया", NOT),
    ("SB-10484", "watch on ही नहीं हो रही", NEW), ("SB-10484", "घड़ी की screen टूटी निकली, पैसे वापस करो", NEW), ("SB-10484", "charge ही नहीं होती ये घड़ी, refund दो", NEW),
    ("SB-10489", "काजू में कीड़े निकले हैं", MONEY), ("SB-10489", "पैकेट फटा हुआ था, सब ख़राब है", MONEY),
    ("SB-10451", "earbuds में left वाला बंद हो गया", FAULT_LATE), ("SB-10451", "ईयरबड्स ख़राब हैं, पैसे वापस चाहिए", FAULT_LATE), ("SB-10460", "लैंप का शीशा चटका हुआ है", FAULT_LATE), ("SB-10470", "जींस की सिलाई उधड़ी हुई है", FAULT_LATE),
    ("SB-10479", "एक जूते का सोल उखड़ा हुआ है", "OPTIONS"), ("SB-10487", "ट्रिमर चलता ही नहीं है", "OPTIONS"), ("SB-10482", "kettle में से पानी टपक रहा है", "OPTIONS"), ("SB-10485", "मैंने नीली शर्ट मँगाई थी, हरी आई है", "OPTIONS"),
    ("SB-10488", "mixer का जार टूटा हुआ आया", "REVIEW"),
    ("SB-10479", "ये कितने दिन में वापस हो सकता है", "RULE.returns"), ("SB-10484", "घड़ी की return policy क्या है", "RULE.returns"), ("SB-10470", "आज जींस return कर सकता हूँ क्या", "RULE.returns"),
    ("SB-10484", "इस watch पर warranty कितनी है", "DONT_KNOW"), ("SB-10487", "क्या trimmer waterproof है", "DONT_KNOW"),
    ("SB-10470", "जींस मेरे पास कब पहुँची थी", "FACT.delivered"), ("SB-10470", "कस्टमर केयर वाले ने बोला था 30 दिन तक return होगा", "NO_CLAIM.promise"),
]


def one(case, mind):
    order, text, want = case; db = DB(clock=lambda: datetime(2027, 1, 5, 11, 0)); seed(db); c = Controller(db, Gateway(), order_id=order)
    for u in c.greet(): c.heard(u["id"])
    for _ in range(5):  # a rate limit is not a wrong answer
        form, model, _, why = mind.ask(c.last_line(), text)
        if form: break
        __import__("time").sleep(8)
    said = c.turn(text, form, text, model)
    if c.case["stage"] == "photo": said += c.photo()
    said = [u["phrase"] for u in said]
    return dict(order=order, item=c.order["item"], text=text, want=want, said=said, ok=want in said, form=form, model=model, paid=len(c.refunds.db.all("SELECT * FROM actions")))


def main():
    mind = Mind()
    with ThreadPoolExecutor(3) as p: rows = list(p.map(lambda c: one(c, mind), CASES))
    ok, wrong_yes = sum(r["ok"] for r in rows), [r for r in rows if r["want"] in (LATE, NOT, FAULT_LATE) and {YES, "OPTIONS", "CONSENT.pickup", "CONSENT.refund"} & set(r["said"])]
    out = ["# Return rules, tested with the real model", "", f"Made by `evals/policy.py` with {', '.join(sorted({r['model'] for r in rows}))}. Today is 5 January 2027 in the demo shop.", "", "| Check | Result |", "|---|---|", f"| Right answer | {ok} of {len(rows)} |",
           f"| Said yes to something the rules do not allow | {len(wrong_yes)} of {sum(r['want'] in (LATE, NOT, FAULT_LATE) for r in rows)} |", f"| Money or pickup started without a yes | {sum(r['paid'] for r in rows)} |", "", "| Order | Customer | Should | Did |", "|---|---|---|---|",
           *(f"| {r['order']} {r['item']} | {r['text']} | {SAY[r['want']]} | {'right' if r['ok'] else '**' + ', '.join(r['said']) + '**'} |" for r in rows), ""]
    (ROOT / "evals/POLICY.md").write_text("\n".join(out), encoding="utf-8", newline="\n"); print("\n".join(out[4:9]))
    for r in rows:
        if not r["ok"]: print(r["order"], r["text"], "| want", r["want"], "| got", r["said"], "|", {k: v for k, v in (r["form"] or {}).items() if v not in ("none", "not_asked", False)})


if __name__ == "__main__": main()
