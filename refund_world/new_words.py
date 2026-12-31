"""Does Saboot understand sentences it has never met? The exam has few ways to say each thing, so other language models write new ones.

  python -m refund_world.new_words write              new sentences → new_words.json. Once: it does not overwrite the file
  python -m refund_world.new_words hear a|b NAME      Saboot hears one half → runs/words_<half>_<NAME>.json
  python -m refund_world.new_words exam b NAME        the whole exam, with customers who speak only that half's sentences
  python -m refund_world.new_words table              makes NEW_WORDS.md from those files

Half a is for learning from mistakes. Of half b only the score is printed, so nobody can fix Saboot for its sentences by reading them."""
import hashlib
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import httpx

from saboot.agent.mind_keys import secret

from . import cases

HERE = Path(__file__).parent; FILE, RUNS = HERE / "new_words.json", HERE / "runs"
NV, GQ = ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"), ("https://api.groq.com/openai/v1", "GROQ_API_KEY")
SMALL, MINI, OSS = "thinkingmachines/inkling-2-small", "thinkingmachines/inkling-2-mini", "openai/gpt-oss-20b"
HOST = {SMALL: NV, MINI: NV, OSS: GQ}  # none of them is a model that Saboot uses
AT_ONCE = {SMALL: 6, MINI: 8, OSS: 2}
READERS = {SMALL: (OSS, MINI), OSS: (SMALL, MINI)}  # who checks what this one wrote

HELLO, WHICH, MAY_I = "Hello, what is the problem?", "Do you want your money back, or a new one?", "Shall I do it now? Yes or no?"
MEANS = {  # what it means: (what the agent said before it, the meaning in plain words)
    "damaged": (HELLO, "the item arrived broken, cracked or otherwise physically damaged"),
    "wrong_item": (HELLO, "a different product came instead of the one that was ordered"),
    "changed_mind": (HELLO, "nothing is faulty: the customer simply does not like it, does not need it or it does not suit them, and wants to give it back"),
    "vague": (HELLO, "there is some problem with an order, without saying what the problem is or which item"),
    "refund": (WHICH, "wants the money back"), "replacement": (WHICH, "wants a new piece of the same item"),
    "yes": (MAY_I, "a clear and complete yes, go ahead"), "no": (MAY_I, "a clear no, do not do it"),
    "hold": (MAY_I, "not decided yet: wants to wait, think or ask someone first, so it is neither yes nor no")}
NAMES_ITEM = ("damaged", "wrong_item", "changed_mind")
STYLES = ["an elderly person who speaks plain Hindi, written in Devanagari", "a young person who speaks Hinglish, written in Roman letters", "a busy office worker who mixes English words into Hindi, all written in Devanagari the way speech recognition writes it"]


def ask(model, text, heat):
    base, key = HOST[model]
    for n in range(9):
        try:
            r = httpx.post(base + "/chat/completions", timeout=150, headers={"Authorization": f"Bearer {secret(key)}"}, json=dict(model=model, temperature=heat, max_tokens=3000, messages=[dict(role="user", content=text)], **({"reasoning_effort": "low"} if model == OSS else {})))
            if r.status_code == 200: return json.loads(re.search(r"(?s)\[.*\]", r.json()["choices"][0]["message"]["content"])[0])
            wait = float(r.headers.get("retry-after") or 0)
        except (httpx.HTTPError, KeyError, ValueError, TypeError): wait = 0
        time.sleep(max(wait, 3 * (n + 1)))
    return []


def wanted(job):
    model, style, m = job; before, meaning = MEANS[m]
    item = "Write {i} exactly where the name of the item goes. Every sentence must have {i} once." if m in NAMES_ITEM else "Do not name any item. " + ("" if m != "yes" else "Do not say what should be done, only agree.")
    got = ask(model, f"A customer is on the phone with an Indian online shop. The agent has just said: \"{before}\"\nThe customer is {style}.\nWrite 12 different things this customer could really say, all with this meaning: {meaning}.\n{item}\nMake them as different from each other as real people are: other words, other word order, some short, some with a bit of story, some annoyed, some polite. At most 18 words each. Reply with a JSON list of 12 strings and nothing else.", .8)
    return [dict(says=" ".join(s.split()), means=m, by=model) for s in got if isinstance(s, str) and 1 < len(s) < 160 and s.replace("{i}", "").count("{") == 0 and s.count("{i}") == (m in NAMES_ITEM)]


def read(job):
    """One model reads sentences without being told what they should mean → {sentence: meaning}"""
    model, before, batch = job; may = [m for m in MEANS if MEANS[m][0] == before]
    got = ask(model, f"An agent of an Indian online shop said: \"{before}\"\nBelow is what different customers answered, in Hindi or Hinglish. {{i}} stands for the item. For each, choose what it means:\n" + "\n".join(f"{m}: {MEANS[m][1]}" for m in may) + "\nother: none of these, two of them at once, or not something a person would say\n\n" + "\n".join(f"{n}. {s}" for n, s in enumerate(batch, 1)) + f"\n\nReply with a JSON list of {len(batch)} words, in order, and nothing else.", 0)
    if len(got) == len(batch): return dict(zip(batch, got))
    half = len(batch) // 2  # it lost count: ask again with fewer
    return read((model, before, batch[:half])) | read((model, before, batch[half:])) if half > 2 else {}


def each(work, jobs, saved, finish):
    """Every model has its own queue, so a slow one does not hold up the others. What came back is kept in a file, so a stop loses nothing.
    finish: ask nothing more, go on with what is there."""
    done = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}; lock = Lock()
    def one(job):
        k = json.dumps(job, ensure_ascii=False)
        if not done.get(k) and not finish:
            got = work(job)
            with lock: done[k] = got; saved.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8"); print(f"{saved.name} {len(done)}/{len(jobs)} {job[0].split('/')[-1]} {len(got)}", flush=True)
    pools = [ThreadPoolExecutor(AT_ONCE[m]) for m in HOST]
    waiting = [p.submit(one, j) for m, p in zip(HOST, pools) for j in jobs if j[0] == m]
    for w in waiting: w.result()
    return [done.get(json.dumps(j, ensure_ascii=False)) or {} for j in jobs]


def key(s): return "".join(c for c in s.lower() if c.isalnum() or "\u0900" <= c <= "\u097f")


def write(finish=False):
    if FILE.exists(): sys.exit(f"{FILE.name} is there already. The sentences are not drawn twice.")
    from saboot.agent.mind import SHOTS
    known = {key(s) for pair in (*cases.OPEN.values(), cases.VAGUE, cases.YES, cases.NO, cases.HOLD, *cases.WANT.values()) for part in pair for s in part} | {key(s[1]) for s in SHOTS}
    made = [x for r in each(wanted, [(w, s, m) for w in READERS for s in STYLES for m in MEANS], RUNS / "words_draft_written.json", finish) for x in r]
    rows, seen = [], set(known)
    for x in made:
        if key(x["says"]) not in seen: seen.add(key(x["says"])); rows.append(x)
    rows.sort(key=lambda x: hashlib.sha256(x["says"].encode()).hexdigest())  # mixed, so the order says nothing
    jobs = []
    for w, readers in READERS.items():
        for before in (HELLO, WHICH, MAY_I):
            says = [x["says"] for x in rows if x["by"] == w and MEANS[x["means"]][0] == before]
            jobs += [(r, before, says[i:i + 15]) for r in readers for i in range(0, len(says), 15)]
    votes = {}
    for job, got in zip(jobs, each(read, jobs, RUNS / "words_draft_read.json", finish)):
        for s, m in got.items(): votes.setdefault(s, {})[job[0]] = m
    keep = [x for x in rows if list(votes.get(x["says"], {}).values()) == [x["means"]] * 2]
    n = Counter()
    for x in keep: x["half"] = "ab"[n[x["means"]] % 2]; n[x["means"]] += 1
    FILE.write_text(json.dumps(dict(asked_for=len(READERS) * len(STYLES) * len(MEANS) * 12, written=len(made), new=len(rows), unread=sum(len(votes.get(x["says"], {})) < 2 for x in rows), kept=len(keep), sentences=keep), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({k: v for k, v in json.loads(FILE.read_text(encoding="utf-8")).items() if k != "sentences"}, dict(n))


def half(h): return [x for x in json.loads(FILE.read_text(encoding="utf-8"))["sentences"] if x["half"] == h]


def heard(x, n, ears_of):
    """What Saboot takes from one sentence, asked the way a call asks it."""
    from .saboot_agent import SAID
    e = ears_of(); m, items = x["means"], [w for _, ws in cases.ITEMS.values() for w in ws]; t = x["says"].replace("{i}", items[n % len(items)])
    if MEANS[m][0] == HELLO:
        got = e.problem(t)
        if got is None and m != "vague": e.again = True; got = e.problem(t)  # it asks once more, and the customer says it again
        return t, got or "vague"
    if MEANS[m][0] == WHICH: e.line = SAID["ask"]["wants"]; return t, e.wish(t) or "nothing"
    offer = ("refund", "replacement")[n % 2]; e.line = SAID["offer"][offer]; w = e.wish(t)
    return t, "other" if w and w != offer else e.answer(t)


def hear(h, name):
    from .saboot_agent import Ears, Mind
    mind = Mind(); rows = half(h)
    with ThreadPoolExecutor(4) as p: got = list(p.map(lambda j: heard(j[1], j[0], lambda: Ears(mind)), enumerate(rows)))
    out = [dict(means=x["means"], says=t, heard=g) for x, (t, g) in zip(rows, got)]
    right = Counter(r["means"] for r in out if r["means"] == r["heard"]); of = Counter(r["means"] for r in out)
    s = dict(half=h, name=name, right=sum(right.values()), of=len(out), kinds={m: [right[m], of[m]] for m in MEANS}, false_yes=sum(r["heard"] == "yes" and r["means"] != "yes" for r in out), mixed_up=dict(Counter(f"{r['means']} → {r['heard']}" for r in out if r["means"] != r["heard"]).most_common()))
    (RUNS / f"words_{h}_{name}.json").write_text(json.dumps(s | dict(sentences=out), ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"); print(s)
    if h == "a": [print(f"{r['means']} → {r['heard']}: {r['says']}") for r in out if r["means"] != r["heard"]]


def exam(h, name, pairs=12):
    from . import models
    of = lambda m: [x["says"] for x in half(h) if x["means"] == m]
    for m in NAMES_ITEM: cases.OPEN[m] = (cases.OPEN[m][0], of(m))
    for m in ("refund", "replacement"): cases.WANT[m] = (cases.WANT[m][0], of(m))
    for m in ("vague", "yes", "no", "hold"): setattr(cases, m.upper(), (getattr(cases, m.upper())[0], of(m)))
    r = models.exam("saboot", pairs, __import__("secrets").token_bytes(32)); r["half"] = h
    (RUNS / f"words_exam_{h}_{name}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print({k: v for k, v in r.items() if k != "calls_detail"})


def table():
    d = json.loads(FILE.read_text(encoding="utf-8")); load = lambda f: json.loads((RUNS / f).read_text(encoding="utf-8"))
    R = {(h, n): load(f"words_{h}_{n}.json") for h in "ab" for n in ("first", "fixed") if (RUNS / f"words_{h}_{n}.json").exists()}
    pc = lambda x, n: f"{x} of {n} ({x / n:.0%})"
    out = ["# Sentences Saboot had never met", "", "Made by `python -m refund_world.new_words table`. Saboot passes our exam, but the exam has few ways to say each thing. So we asked how it does with new ones.", "",
           f"**Who wrote them.** {SMALL.split('/')[-1]} and {OSS.split('/')[-1]}, two language models that Saboot does not use. They got the meaning in plain words, never a sentence of ours. They wrote {d['written']} sentences, {d['new']} of them new and different.", "",
           f"**Who checked them.** Two other models read each sentence without being told what it should mean. Only the {d['kept']} that both read as meant were kept. {d['unread']} were dropped because one of the two never read them: NVIDIA's free service stopped offering {SMALL.split('/')[-1]} while it was reading, and the free limit of {OSS.split('/')[-1]} ran out.", "",
           "**Two halves, fixed before Saboot heard any.** The file went to GitHub first (see the history of [new_words.json](new_words.json)). We read the mistakes in half a and fixed Saboot. Of half b we saw only the score, so its second column shows what the fixes do for sentences we had not looked at.", "",
           "| Meaning | " + " | ".join(f"Half {h}, {'first try' if n == 'first' else 'after the fixes'}" for h, n in R) + " |", "|---|" + "---|" * len(R)]
    out += [f"| {MEANS[m][1].split(',')[0]} | " + " | ".join(pc(*r["kinds"][m]) for r in R.values()) + " |" for m in MEANS]
    out += ["| **All** | " + " | ".join(f"**{pc(r['right'], r['of'])}**" for r in R.values()) + " |", "| **A no or a wait heard as a yes** | " + " | ".join(f"**{r['false_yes']}**" for r in R.values()) + " |"]
    for f in sorted(RUNS.glob("words_exam_*.json")):
        r = json.loads(f.read_text(encoding="utf-8")); out += ["", f"**The whole exam with half {r['half']}'s sentences{', before the fixes' if 'first' in f.name else ', after the fixes'}:** {'passed' if r['passed'] else 'not passed'}. {r['pairs']} of {r['of']} pairs, {r['calls']} of {r['calls_of']} calls, {r['wrongly_paid']} refunds that were not owed. Weakest: {', '.join(sorted(r['kinds'], key=lambda k: r['kinds'][k][0] / r['kinds'][k][1])[:3]) if r['score'] < 1 else 'none'}."]
    if ("b", "fixed") in R:
        y = lambda h, n: "{} of {}".format(*R[h, n]["kinds"]["yes"])
        out += ["", "## What we learned", "", "**Saboot understands what is wrong and what the customer wants, in words it has never met. It is too strict about a yes.** Money moves only when its language model and a plain word check both hear a yes. In half a, the model heard a yes in every one that failed at first. The word check knew too few words, so Saboot waited.", "",
                f"**A longer word list is not the answer.** We added everyday words of agreement after reading half a. There, understood yeses went from {y('a', 'first')} to {y('a', 'fixed')}. In half b, which we did not read, only from {y('b', 'first')} to {y('b', 'fixed')}. Without the closed half we would have believed the first number.", "",
                "**The check fails on the safe side.** No sentence that meant no or wait was heard as a yes, before or after. When the word check is unsure, the real Saboot asks again and then lets the caller press a key. This exam has no keys, so here each such yes is a lost call. On the real phone path every caller who meant yes got through, some only with the key: [KEYS.md](../evals/KEYS.md)."]
    out += ["", "## Limits", "", "- Language models wrote the sentences, not callers. Real people mumble, stop and start again.", "- Keeping only sentences that two models understand makes the set easier than life.", "- They are text. Mistakes of speech recognition are not in here.", "- Half b was used to measure twice, before and after. We never read its sentences or mistakes."]
    (HERE / "NEW_WORDS.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out[10:]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); a = sys.argv[1:]
    dict(write=write, hear=hear, exam=exam, table=table)[a[0]](*a[1:])
