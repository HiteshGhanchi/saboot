"""Asks one Future AGI eval whether a proposed answer says only what its source says. Uses about 1 credit each time.

An answer the team writes may be spoken to customers only after this passes and a person approves it (core/learn.py)."""
import httpx

from . import trace
from .mind_keys import secret

URL, EVAL, MODEL = "https://api.futureagi.com/sdk/api/v1/new-eval/", "conversation_hallucination", "turing_flash"


def passed(v):
    """The evals answer in different forms: true, 0.9, 'Passed', ['Failed']. None means there was no usable answer."""
    if isinstance(v, (list, tuple)): v = v[0] if len(v) == 1 else None
    if isinstance(v, dict): v = v.get("score", v.get("output", v.get("result")))
    if isinstance(v, (bool, int, float)): return v >= .5
    return {"pass": True, "passed": True, "true": True, "fail": False, "failed": False, "false": False}.get(str(v).strip().lower())


def supported(question, answer, source, http=httpx):
    """→ (True, False or None when there was no verdict, the reason)"""
    keys = {"X-Api-Key": secret("FI_API_KEY"), "X-Secret-Key": secret("FI_SECRET_KEY")}
    if not all(keys.values()):
        return None, "The Future AGI keys are not set, so the answer cannot be checked."
    body = dict(eval_name=EVAL, model=MODEL, inputs=dict(conversation=trace.mask(f"Customer: {question}\nAgent: {answer}"), context=trace.mask(source)))
    try:
        r = http.post(URL, json=body, headers=keys, timeout=60)
        r.raise_for_status()
        x = r.json()["result"][0]
        x = x["evaluations"][0] if "evaluations" in x else x
        ok = passed(x.get("output", x.get("value")))
        return ok, str(x.get("reason") or "")[:600] if ok is not None else "The eval gave no usable answer."
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
        return None, f"Future AGI could not be reached: {type(e).__name__}"
