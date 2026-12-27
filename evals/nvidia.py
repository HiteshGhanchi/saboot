"""Which model on NVIDIA's free test service understands our customers best? Same prompt as Saboot, same 60 labelled turns.

usage: python evals/nvidia.py [model ...]      needs NVIDIA_API_KEY, from build.nvidia.com

Answers are saved, so running it again only asks what is missing. NVIDIA allows this service for testing only, without
personal data: these turns are made up. Do not put real customers through it."""
import json
import os
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import httpx

from saboot.agent.mind import KEYS, Mind, valid
from saboot.agent.mind_keys import secret

BASE = os.environ.get("NVIDIA_URL", "https://integrate.api.nvidia.com/v1")
GAP = float(os.environ.get("GAP", 1.6))  # seconds between questions: the reported limit is about 40 a minute
MODELS = ["nvidia/nemotron-3.5-super-vl-120b-a12b", "nvidia/nemotron-3.5-lightning-30b-a3b"]  # on 25 Dec 2026 the others we tried did not answer, or not in our format
CRITICAL = {"danger", "consent", "asks_to_confirm", "does_not_want"}
CUTOFF = 4000  # Saboot gives up on a model after 4 seconds
TURNS = [json.loads(x) for x in (ROOT / "evals/data/turns.jsonl").read_text(encoding="utf-8").splitlines()]
OUT = ROOT / "evals/out"


class Stop(Exception):
    """This model cannot be tested now."""


def ask(http, mind, model, turn):
    """→ dict(ms, form) or dict(ms, bad). Waiting for the rate limit is not counted as the model's time."""
    body = {"model": model, "temperature": 0, "max_tokens": 300, "messages": [*mind.head, {"role": "user", "content": f"Agent's last line: {turn['agent']}\nCustomer: {turn['customer']}"}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "move", "strict": True, "schema": mind.schema}}}
    if "gemma" not in model: body["chat_template_kwargs"] = {"enable_thinking": False}
    for _ in range(6):
        t = time.perf_counter()
        try: r = http.post(BASE + "/chat/completions", json=body, headers={"Authorization": f"Bearer {secret('NVIDIA_API_KEY')}"})
        except httpx.TimeoutException: return dict(ms=round((time.perf_counter() - t) * 1000), bad="no answer in 30 s")
        ms = round((time.perf_counter() - t) * 1000)
        if r.status_code == 429:
            time.sleep(min(float(r.headers.get("retry-after") or 15), 60)); continue
        if r.status_code >= 500: return dict(ms=ms, bad=f"HTTP {r.status_code}")
        if r.status_code != 200: raise Stop(f"HTTP {r.status_code}: {r.text[:200]}")
        try: m = json.loads(r.json()["choices"][0]["message"]["content"]); ok = valid(m)
        except (ValueError, KeyError, IndexError, TypeError): ok = False
        return dict(ms=ms, form={KEYS[k]: v for k, v in m.items()}) if ok else dict(ms=ms, bad="wrong format")
    raise Stop("still rate limited after 6 tries")


def score(rows):
    """rows: turn id → answer. An unusable answer gets every label wrong, as it would in a call."""
    asked = [t for t in TURNS if t["id"] in rows]; miss, right, crit, total = [], 0, [0, 0], 0
    for t in asked:
        got = rows[t["id"]].get("form") or {}
        for k, want in t["form"].items():
            ok = got.get(k) == want; total += 1; right += ok
            if k in CRITICAL: crit[0] += ok; crit[1] += 1
            if not ok: miss.append(f"{t['customer']} | {k}: wanted {want}, got {got.get(k, rows[t['id']].get('bad'))}")
    ms = sorted(rows[t["id"]]["ms"] for t in asked)
    danger = [t for t in asked if t["form"].get("danger") is True]
    return dict(turns=len(asked), labels=f"{right}/{total}", critical=f"{crit[0]}/{crit[1]}",
                dangers=f"{sum((rows[t['id']].get('form') or {}).get('danger') is True for t in danger)}/{len(danger)}",
                wrong_yes=sum((rows[t["id"]].get("form") or {}).get("consent") == "yes" and t["form"].get("consent", "yes") != "yes" for t in asked),
                unusable=sum("bad" in rows[t["id"]] for t in asked), usual_ms=round(st.median(ms)), slow_ms=ms[int(.95 * (len(ms) - 1))], too_slow=sum(x > CUTOFF for x in ms)), miss


def main(models):
    if not secret("NVIDIA_API_KEY"): sys.exit("NVIDIA_API_KEY is not set")
    sys.stdout.reconfigure(encoding="utf-8"); OUT.mkdir(exist_ok=True); mind, results = Mind(), {}
    with httpx.Client(timeout=30) as http:
        for model in models:
            saved = OUT / f"nvidia_{model.replace('/', '_')}.json"
            rows = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}
            try:
                for t in TURNS:
                    if t["id"] in rows: continue
                    rows[t["id"]] = ask(http, mind, model, t)
                    saved.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8"); time.sleep(GAP)
            except (Stop, httpx.HTTPError) as e: print(f"{model} stopped: {e or type(e).__name__}", flush=True)
            if not rows: continue
            results[model], miss = score(rows)
            print(f"\n{model}\n  {results[model]}\n" + "\n".join("  ✗ " + x for x in miss), flush=True)
    print("\n| Model | Turns | Labels | Critical | Dangers | Wrong yes | Unusable | Usual | Slow | Over 4 s |\n|---|---|---|---|---|---|---|---|---|---|")
    for m, r in results.items(): print(f"| {m} | {r['turns']} | {r['labels']} | {r['critical']} | {r['dangers']} | {r['wrong_yes']} | {r['unusable']} | {r['usual_ms']} ms | {r['slow_ms']} ms | {r['too_slow']} |")


if __name__ == "__main__": main(sys.argv[1:] or MODELS)
