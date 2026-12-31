"""Builds the page where people watch the refund desk and try it themselves: python web/exam.py

web/exam.html is the source. This puts the fonts, the exam's own Python files, some calls and the recorded runs of language models into one file,
docs/exam/index.html. New customers, the whole exam and "Your turn" run those Python files in the browser, so nothing is imitated."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "web")]
from refund_world import jobs, play, world  # noqa: E402
from slides import data  # noqa: E402

FILES = ["__init__.py", "agents.py", "cases.py", "grade.py", "jobs.py", "play.py", "warranty.py", "world.py"]
READY = {"refund": ["careful", "always_pay", "always_a_person", "spots_twins"], "warranty": ["careful", "believes_the_date"]}  # these play at once, before Python has loaded
PYODIDE = dict(src="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/pyodide.js", integrity="sha384-Hcsv6LxK5rH9vVB+a/+cLJZR3kIIM2Y851r6waxy+9JInvSROiD1bTMk748pYdat")


def files(): return {n: (ROOT / "refund_world" / n).read_text(encoding="utf-8") for n in FILES}


def models():
    """The first pair of each kind from every saved run. Both calls must be there."""
    names, out = [], {}
    for job, files_ in (("refund", "world_*.json"), ("warranty", "warranty_*.json")):
        for f in sorted((ROOT / "refund_world/runs").glob(files_)):
            r = json.loads(f.read_text(encoding="utf-8")); id_ = "run_" + r["name"].replace("-", "_"); key = ("" if job == "refund" else job + "_") + id_; pairs = {}
            for c in r["calls_detail"]: pairs.setdefault((c["key"][2], c["key"][0]), {})[c["key"][1]] = c
            out[key] = {}
            for (kind, _), two in sorted(pairs.items(), key=lambda p: p[0][1]):
                if len(two) == 2 and kind not in out[key]:
                    out[key][kind] = dict(agent=id_, kind=kind, calls=[dict(history=two[s]["history"], passed=two[s]["passed"], failed=[k for k, v in two[s]["checks"].items() if v is not True], shows=jobs.JOBS[job].SHOWS[kind], fact=None, right=None) for s in (0, 1)])
            names.append(dict(id=id_, job=job, name=("Saboot, our support agent" if r["model"] == "Saboot" else r["model"].split("/")[-1] + ", alone") + f": {r['pairs']} of {r['of']} pairs"))
    return names, out


def build():
    static = ROOT / "saboot/api/static"
    fonts = "".join(l for l in (static / "base.css").read_text(encoding="utf-8").splitlines(True) if l.startswith("@font-face"))
    fonts = re.sub(r"url\(([^)]+)\)", lambda m: f"url({data(static / m[1])})", fonts)
    mark = re.search(r"<path.*</?.*?>(?=</svg>)", (static / "icon.svg").read_text())[0]
    names, recorded = models(); fixed = hashlib.sha256(b"the calls that are ready when the page opens").digest()  # the same page every time it is built
    for job, names_ in READY.items():
        for a in names_: recorded[("" if job == "refund" else job + "_") + a] = {k: json.loads(play.pair(a, k, fixed, job)) for k in jobs.JOBS[job].TWINS}
    text = json.dumps(dict(files=files(), models=names, recorded=recorded, rules=world.RULES, pyodide=PYODIDE), ensure_ascii=False).replace("<", "\\u003c")
    t = (ROOT / "web/exam.html").read_text(encoding="utf-8").replace("/*FONTS*/", fonts).replace("<!--MARK-->", mark).replace("/*DATA*/{}", text)
    out = ROOT / "docs/exam"; out.mkdir(exist_ok=True); (out / "index.html").write_text(t, encoding="utf-8", newline="\n")
    print(f"{len(names)} recorded models, {(out / 'index.html').stat().st_size // 1000} KB")


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); build()
