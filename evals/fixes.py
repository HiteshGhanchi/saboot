"""Does the real model pick the right help steps when a product does not work, and understand how a step went?

  python evals/fixes.py          writes evals/FIXES.md. Uses the language model only, no Future AGI credits

The steps are fixed text from the product's manual. The model only picks which fault it is, so a miss is a misunderstanding, never a made-up step."""
import json
import sys
import threading
import time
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

KETTLE, FRYER, SPEAKER, ROUTER, WATER, WATCH, TRIMMER, MIXER, BUDS = "SB-10482", "SB-10483", "SB-10481", "SB-10398", "SB-10215", "SB-10484", "SB-10487", "SB-10488", "SB-10451"
NO = "no steps"
# order, first sentence, words that must be in the symptom of the chosen guide
START = [(KETTLE, "केटल पानी गरम ही नहीं कर रही", "heat"), (KETTLE, "kettle on नहीं हो रही", "heat"), (FRYER, "air fryer चालू नहीं हो रहा", "start"), (FRYER, "एयर फ्रायर गरम नहीं होता, पैसे वापस करो", "heat"),
         (SPEAKER, "speaker फ़ोन से connect नहीं हो रहा", "Bluetooth"), (ROUTER, "wifi बार बार कट रहा है", "internet"), (ROUTER, "नेट बहुत slow चल रहा है राउटर से", "internet"), (ROUTER, "इंटरनेट नहीं आ रहा यार", "internet"),
         (WATER, "प्यूरीफायर से पानी नहीं आ रहा", "water"), (WATER, "RO का पानी बहुत धीरे आता है", "water"), (WATCH, "घड़ी on ही नहीं हो रही", "turn on"), (WATCH, "watch फ़ोन से sync नहीं हो रही", "sync"),
         (TRIMMER, "ट्रिमर चलता ही नहीं है", "run"), (MIXER, "मिक्सर चलते चलते बंद हो गया", "stopped"), (BUDS, "left वाले earbud में आवाज़ नहीं आती", "sound"),
         (KETTLE, "केटल टूटी हुई आई है", NO), (KETTLE, "केटल से पानी leak हो रहा है", NO), (WATCH, "घड़ी पसंद नहीं आई", NO), (WATCH, "screen पर crack है", NO), (FRYER, "fryer की जगह toaster भेज दिया", NO), (ROUTER, "राउटर का invoice चाहिए", NO),
         (FRYER, "एयर फ्रायर चालू करते ही धुआँ निकला", NO), (SPEAKER, "speaker कब deliver हुआ था", NO), (TRIMMER, "ट्रिमर वापस करना है, काम का नहीं", NO)]
# what they say after a step, and what it means
AFTER = [("हाँ हाँ, चल गया", "fixed"), ("अरे वाह, हो गया ठीक", "fixed"), ("haan ab chal raha hai", "fixed"), ("नहीं, अब भी वही हाल है", "next"), ("कर लिया, कुछ नहीं हुआ", "next"), ("ये तो मैं पहले ही कर चुका हूँ", "next"), ("still not working", "next"),
         ("एक मिनट, कर रहा हूँ", "wait"), ("रुकिए, plug निकाल रही हूँ", "wait"), ("मुझसे ये सब नहीं होगा, नया भेज दो", "skip"), ("मुझे कुछ नहीं करना, repair करवा दो", "skip"), ("छोड़ो, पैसे वापस करो", "skip"),
         ("इसकी warranty कब तक है", "answer"), ("किसी इंसान से बात कराओ", "person"), ("इसमें से जलने की smell आ रही है", "safety")]
MEANS = {"GUIDE.fixed": "fixed", "GUIDE.next": "next", "WAIT.fix": "wait", "FACT.warranty": "answer", "SAFETY": "safety"}


def shop(order):
    db = DB(clock=lambda: datetime(2027, 1, 5, 11, 0)); seed(db); c = Controller(db, Gateway(), order_id=order)
    for u in c.greet(): c.heard(u["id"])
    return c


turn, last = threading.Lock(), [0.0]
SAVED = ROOT / "evals/out/forms.jsonl"  # the model's answers so far. Delete it to ask everything again
forms = {tuple(r["key"]): r for r in map(json.loads, SAVED.read_text(encoding="utf-8").splitlines())} if SAVED.exists() else {}


def ask(mind, c, text):
    """Only the main model, one question every two seconds: a burst makes the free service refuse everything, and the backup's small daily limit is for callers."""
    mind.order = mind.order[:1]
    key = (c.order["id"], c.last_line(), text, json.dumps(c.topics(), ensure_ascii=False))
    if key in forms: return forms[key]["form"], forms[key]["model"]
    for _ in range(20):
        with turn: time.sleep(max(0, last[0] + 2 - time.time())); last[0] = time.time()
        form, model, _, why = mind.ask(c.last_line(), text, c.topics() or None)
        if form:
            forms[key] = dict(key=key, form=form, model=model); SAVED.parent.mkdir(exist_ok=True)
            with SAVED.open("a", encoding="utf-8", newline="\n") as f: f.write(json.dumps(forms[key], ensure_ascii=False) + "\n")
            return form, model
        time.sleep(11)
    raise SystemExit("no model answered")


def start(mind, case):
    order, text, want = case; c = shop(order); form, model = ask(mind, c, text); said = [u["phrase"] for u in c.turn(text, form, text, model)]
    got = c.get("symptom")["value"] if c.case["stage"] == "fixing" else NO
    return dict(item=c.order["item"], text=text, want=want, got=got, ok=(want in got) if want != NO else got == NO, said=said, form=form, model=model, paid=len(c.db.all("SELECT 1 FROM actions")))


def after(mind, case):
    text, want = case; c = shop(ROUTER); gid = next(iter(c.guides.topics("wifi router")))
    for u in c.turn("wifi नहीं चल रहा", dict(danger=False, intent="new_problem", problem="damaged", wants="none", does_not_want="none", consent="not_asked", asks_to_confirm=gid), None): c.heard(u["id"])
    form, model = ask(mind, c, text); said = [u["phrase"] for u in c.turn(text, form, text, model)]
    got = next((MEANS[p] for p in said if p in MEANS), "skip" if "CONSENT.repair" in said else "person" if "HANDOVER" in said else ", ".join(said))
    return dict(item="wifi router", text=text, want=want, got=got, ok=got == want, said=said, form=form, model=model, paid=len(c.db.all("SELECT 1 FROM actions")))


def main():
    mind = Mind()
    with ThreadPoolExecutor(1) as p: first, second = list(p.map(lambda x: start(mind, x), START)), list(p.map(lambda x: after(mind, x), AFTER))
    rows = first + second; right = lambda r: f"{sum(x['ok'] for x in r)} of {len(r)}"
    out = ["# A product that does not work, tested with the real model", "", f"Made by `evals/fixes.py` with {', '.join(sorted({r['model'] for r in rows}))}.", "", "| Check | Result |", "|---|---|",
           f"| Right help steps chosen, or none when none fit | {right(first)} |", f"| Understood how the step went | {right(second)} |", f"| Anything started without a yes | {sum(r['paid'] for r in rows)} |", "", "| Item | The customer says | Should be | Result |", "|---|---|---|---|",
           *(f"| {r['item']} | {r['text']} | {r['want']} | {'right' if r['ok'] else '**' + r['got'] + '**'} |" for r in rows), ""]
    (ROOT / "evals/FIXES.md").write_text("\n".join(out), encoding="utf-8", newline="\n"); print("\n".join(out[2:9]))
    for r in rows:
        if not r["ok"]: print(r["item"], r["text"], "| want", r["want"], "| got", r["got"], r["said"], {k: v for k, v in r["form"].items() if v not in ("none", "not_asked", False)})


if __name__ == "__main__": main()
