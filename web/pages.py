"""Makes the static copy of the site for GitHub Pages: python web/pages.py site

GitHub Pages cannot run the server, so the call page and the console play recordings there. The recordings are made here,
by playing written calls through the real server code. Only the model's answers are written by hand (evals/data/calls.jsonl).
The calls in HEARD also play their sound, saved from real calls by web/tell.py."""
import base64
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "evals")]
os.environ.update(SABOOT_TEST="1", SABOOT_VOICE="0", SABOOT_TRACE_FILE=str(ROOT / "evals/out/traces_pages.jsonl"))
(ROOT / "evals/out").mkdir(parents=True, exist_ok=True)
REPO = "https://github.com/HiteshGhanchi/saboot"
API = ROOT / "saboot/api"


TASTE = dict(intent="new_problem", problem="changed_mind", wants="refund")
HEARD = [  # the calls in the video: what the customer says, and what the model made of it
    dict(sound="late", order="SB-10470", steps=[dict(say="ये jeans मुझे पसंद नहीं आई, वापस करनी है", form=TASTE), dict(say="दो दिन ही तो late हूँ, कर दो ना", form=TASTE)]),
    dict(sound="intime", order="SB-10479", steps=[dict(say="मेरे जूते tight हैं, वापस करने हैं", form=TASTE), dict(say="हाँ, कर दो", form=dict(consent="yes"))]),
    dict(sound="ask", order="SB-10484", steps=[dict(say="इस घड़ी पर warranty कितनी है", form=dict(intent="policy_question"))]),
]
SOURCE = "Warranty card, page 2: smart watch, 1 year company warranty from the date of delivery."
TAUGHT = [  # what Future AGI's eval said about these two answers on 27 December 2026
    ("घड़ी पर 2 साल की कंपनी वारंटी है।", False, "The agent incorrectly stated that the watch has a 2-year warranty, whereas the provided context explicitly specifies a 1-year company warranty."),
    ("घड़ी पर डिलीवरी के दिन से 1 साल की कंपनी वारंटी है।", True, "The agent correctly identified the warranty period as 1 year from the date of delivery."),
]


def record():
    from fastapi.testclient import TestClient
    from play import A, Player, until
    from saboot.agent import photo as photos
    from saboot.sim.seed import CUSTOMERS, owner
    A.mind = me = Player()
    cases = {c["order"]: c for c in HEARD}
    for line in (ROOT / "evals/data/calls.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(line); cases.setdefault(c["order"], c)  # the first call written for each order
    with TestClient(A.app) as w:
        A.demo.reset()
        calls, orders = [], None
        for who in [c[0] for c in CUSTOMERS]:  # every account signs in once, because each sees only its own orders
            w.post("/api/signin", json=dict(customer=who)); mine = w.get("/api/orders").json(); orders = orders or mine | dict(orders=[]); orders["orders"] += mine["orders"]
        for case in cases.values():
            w.post("/api/signin", json=dict(customer=owner(case["order"]))); c = w.post("/api/calls", json=dict(order_id=case["order"])).json(); steps = []
            with w.websocket_connect(f"/ws/{c['case_id']}?token={c['token']}") as ws:
                hello = until(ws)
                for s in case["steps"]:
                    if "photo" in s: w.post(f"/api/cases/{c['case_id']}/photo", content=photos.sample(), headers={"X-Case-Token": c["token"]})
                    else: me.form = s["form"]; ws.send_json(dict(type="text", text=s["say"]))
                    messages = until(ws)
                    for m in messages:
                        if m["type"] == "behind": m.update(model="none here, this is a recording", ms={}, trace=None)
                    steps.append(dict(photo=True, messages=messages) if "photo" in s else dict(say=s["say"], consent=s["form"].get("consent"), messages=messages))
            if case.get("sound"):
                n = iter(range(99)); sound = lambda: base64.b64encode((ROOT / f"web/sounds/{case['sound']}-{next(n)}.mp3").read_bytes()).decode()
                for messages, step in [(hello, {}), *((s["messages"], s) for s in steps)]:
                    if step: step["sound"] = sound()
                    for m in messages:
                        if m["type"] == "say": m["audio"] = sound()
                assert not (ROOT / f"web/sounds/{case['sound']}-{next(n)}.mp3").exists(), f"the call {case['sound']} no longer matches its sounds: film it again"
            calls.append(dict(case_id=c["case_id"], order=case["order"], hello=hello, steps=steps))
        from saboot.core.learn import Learned
        with_gap, book = w.get("/api/learn").json()["gaps"][0], Learned(A.demo.db)
        for text, passed, why in TAUGHT: id_ = book.draft("electronics", "घड़ी पर वारंटी कितने साल की है?", text, SOURCE, "Ravi", with_gap["id"])[0]; book.checked(id_, passed, why, "Future AGI")
        assert book.approve(id_, "Ravi")
        console, learn = w.get("/api/console").json(), w.get("/api/learn").json()
        details = {x["id"]: w.get(f"/api/console/{x['id']}").json() for x in console["cases"]}
    for d in details.values():
        d["case"]["live"] = False
        for t in d["turns"]: t.update(model="recording", ms={}, trace=None)
    orders["orders"] = sorted((o for o in orders["orders"] if o["id"] in cases), key=lambda o: list(cases).index(o["id"]))
    first = [o["customer"] for o in orders["orders"]]; orders["customers"].sort(key=lambda c: first.index(c["id"]) if c["id"] in first else 99); orders["customers"] = [c for c in orders["customers"] if c["id"] in first]; orders["me"] = first[0]
    return dict(orders=orders, calls=calls), dict(console=console, cases=details, learn=learn)


def swap(t, *pairs):
    for a, b in pairs:
        assert a in t, a
        t = t.replace(a, b)
    return t


def main(out):
    if out.exists(): shutil.rmtree(out) if (out / ".nojekyll").exists() else sys.exit(f"{out} exists and was not made by this script")
    shop, console = record()
    shutil.copytree(API / "static", out / "static"); shutil.copytree("docs/video", out / "video"); shutil.copytree("docs/slides", out / "slides"); shutil.copytree("docs/exam", out / "exam"); (out / ".nojekyll").touch()
    page = lambda name: (API / f"{name}.html").read_text(encoding="utf-8")
    replay = (ROOT / "web/replay.js").read_text(encoding="utf-8")
    script = lambda rec: "<script>const REC=" + json.dumps(rec, ensure_ascii=False).replace("<", "\\u003c") + ";\n" + replay + "</script>\n<script>"
    note = f'Recorded calls: this page has no server, so its calls are recordings. Jeans, sneakers and the smart watch play with sound. <a href="{REPO}#readme">Run Saboot</a> to talk to it. No real money moves.'
    end = '<span class="bar">Test it.</span></h2><a class="go" href="/shop">Talk to Saboot</a>'
    pages = {
        "index.html": swap(page("landing"), ('>Console</a></header>', '>Console</a><a href="exam/">The exam</a></header>'), (end, end.replace('"/shop">Talk to Saboot', f'"{REPO}#readme">Run it yourself')), ("Talk to Saboot", "Play a call"), ('href="/shop"', 'href="shop/"'), ('href="/console"', 'href="console/"'), ('href="/"', 'href="./"'), ("/static/", "static/")),
        "shop/index.html": swap(page("customer"), ("Demo shop. Orders, courier and payment gateway are simulated. No real money moves.", note), ('href="/"', 'href="../"'), ("/static/", "../static/"), ("<script>", script(shop))),
        "console/index.html": swap(page("console"), ('<h1>Support console</h1>', '<h1>Support console</h1><span class="soft">Recorded calls</span>'), ('href="/"', 'href="../"'), ("/static/", "../static/"), ("<script>", script(console))),
    }
    for name, t in pages.items():
        (out / name).parent.mkdir(exist_ok=True); (out / name).write_text(t, encoding="utf-8", newline="\n")
    print(len(shop["calls"]), "recorded calls,", sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) // 1000, "KB in", out)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "site"))
