"""Makes the static copy of the site for GitHub Pages: python web/pages.py site

GitHub Pages cannot run the server, so the call page and the console play recordings there. The recordings are made here,
by playing written calls through the real server code. Only the model's answers are written by hand (evals/data/calls.jsonl)."""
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


def record():
    from fastapi.testclient import TestClient
    from play import A, Player, until
    A.mind = me = Player()
    cases = {}
    for line in (ROOT / "evals/data/calls.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(line); cases.setdefault(c["order"], c)  # the first call written for each order
    with TestClient(A.app) as w:
        A.demo.reset()
        orders, calls = w.get("/api/orders").json(), []
        for case in cases.values():
            c = w.post("/api/calls", json=dict(order_id=case["order"])).json(); steps = []
            with w.websocket_connect(f"/ws/{c['case_id']}?token={c['token']}") as ws:
                hello = until(ws)
                for s in case["steps"]:
                    if "photo" in s: w.post(f"/api/cases/{c['case_id']}/photo", content=b"\xff\xd8\xff1", headers={"X-Case-Token": c["token"]})
                    else: me.form = s["form"]; ws.send_json(dict(type="text", text=s["say"]))
                    messages = until(ws)
                    for m in messages:
                        if m["type"] == "behind": m.update(model="none here, this is a recording", ms={}, trace=None)
                    steps.append(dict(photo=True, messages=messages) if "photo" in s else dict(say=s["say"], consent=s["form"].get("consent"), messages=messages))
            calls.append(dict(case_id=c["case_id"], order=case["order"], hello=hello, steps=steps))
        console = w.get("/api/console").json()
        details = {x["id"]: w.get(f"/api/console/{x['id']}").json() for x in console["cases"]}
    for d in details.values():
        d["case"]["live"] = False
        for t in d["turns"]: t.update(model="recording", ms={}, trace=None)
    orders["orders"] = [o for o in orders["orders"] if o["id"] in cases]
    return dict(orders=orders, calls=calls), dict(console=console, cases=details)


def swap(t, *pairs):
    for a, b in pairs:
        assert a in t, a
        t = t.replace(a, b)
    return t


def main(out):
    if out.exists(): shutil.rmtree(out) if (out / ".nojekyll").exists() else sys.exit(f"{out} exists and was not made by this script")
    shop, console = record()
    shutil.copytree(API / "static", out / "static"); shutil.copytree("docs/video", out / "video"); (out / ".nojekyll").touch()
    page = lambda name: (API / f"{name}.html").read_text(encoding="utf-8")
    replay = (ROOT / "web/replay.js").read_text(encoding="utf-8")
    script = lambda rec: "<script>const REC=" + json.dumps(rec, ensure_ascii=False).replace("<", "\\u003c") + ";\n" + replay + "</script>\n<script>"
    note = f'Recorded calls: this page has no server, so press Send to play each line. <a href="{REPO}#readme">Run Saboot</a> to talk to it. No real money moves.'
    end = '<span class="bar">Test it.</span></h2><a class="go" href="/shop">Talk to Saboot</a>'
    pages = {
        "index.html": swap(page("landing"), (end, end.replace('"/shop">Talk to Saboot', f'"{REPO}#readme">Run it yourself')), ("Talk to Saboot", "Play a call"), ('href="/shop"', 'href="shop/"'), ('href="/console"', 'href="console/"'), ('href="/"', 'href="./"'), ("/static/", "static/")),
        "shop/index.html": swap(page("customer"), ("Demo shop. Orders, courier and payment gateway are simulated. No real money moves.", note), ("You can talk or type.", "This page plays a recording of it."), ('href="/"', 'href="../"'), ("/static/", "../static/"), ("<script>", script(shop))),
        "console/index.html": swap(page("console"), ('<h1>Support console</h1>', '<h1>Support console</h1><span class="soft">Recorded calls</span>'), ('href="/"', 'href="../"'), ("/static/", "../static/"), ("<script>", script(console))),
    }
    for name, t in pages.items():
        (out / name).parent.mkdir(exist_ok=True); (out / name).write_text(t, encoding="utf-8", newline="\n")
    print(len(shop["calls"]), "recorded calls,", sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) // 1000, "KB in", out)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "site"))
