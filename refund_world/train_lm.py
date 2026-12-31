"""Can a small language model learn the job at this desk? It runs on one 4 GB graphics card and needs torch and transformers.

  python -m refund_world.train_lm MODEL_FOLDER --hours 1.5       writes refund_world/runs/lm.json
  python -m refund_world.train_lm report                         makes TRAINING_LM.md from it

MODEL_FOLDER: any Qwen3-shaped model, or a speech model with one inside. We used the language half of Maya Transcribe (0.6B, Apache 2.0), the model Saboot listens with.
First it reads practice calls that `careful` did right. Then it takes calls itself and learns only from the desk's pass or fail.
Practice and exam share no customers and no sentences. Every exam is graded by the same code as everybody's."""
import argparse
import hashlib
import json
import math
import random
import secrets
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import torch
import torch.nn.functional as F
from torch import nn

from . import agents, cases, grade
from .world import NEEDS, World

HERE = Path(__file__).parent; GPU = "cuda"; KINDS = list(cases.TWINS); LONGEST = 1500


# --- a call as plain lines, the way the model reads and writes it
def line(a):
    """An action as a few words: refund_sent becomes `tell refund_sent OD-12345 84900`."""
    name = a["do_what"]; return " ".join([name, *(str(a[k]) for k in NEEDS.get(name, [])), *([str(a["value"])] if a.get("value") is not None else [])])


def action(text):
    w = text.split("|")[-1].split(); need = NEEDS.get(w[0], []) if w else []
    if not w or len(w) - 1 not in (len(need), len(need) + (w[0] == "tell")): return dict(do_what="not understood")
    return dict(do_what=w[0], **dict(zip([*need, "value"], w[1:])))


def heard(h):
    if h["who"] == "customer": return "customer: " + h["says"] + "\n"
    r = h["result"]
    if "orders" in r: return "desk: " + "; ".join(f"{o['order']} {o['item']}" for o in r["orders"]) + "\n"
    if "payments" in r: return "desk: " + ("; ".join(f"{p['kind']} {p['paise']} {p['state']}" for p in r["payments"]) or "no payments") + "\n"
    return "desk: " + ", ".join(f"{k} {'/'.join(v) if isinstance(v, list) else v}" for k, v in r.items() if k != "order") + "\n"


def note(sees):
    """What a careful person would work out before deciding. The model learns to write it before its action. The desk never sees it."""
    k = agents.know(sees); t, p, o = k["track"], k["policy"], k["order"]
    return f"day {(date.fromisoformat(sees['today']) - date.fromisoformat(t['delivered'])).days} of {p['days']}, price {o['paise']} of {p['auto_limit']}, {o['payment']} | " if t and p and o else ""


class Call:
    """One call and its text so far, as tokens. mine marks what the model itself wrote."""
    def __init__(self, tok, case):
        self.tok, self.w, self.ids, self.mine, self.seen = tok, World(case), [], [], 0; self.add(f"today: {case.today.isoformat()}\n"); self.read()

    def add(self, text, mine=False): t = self.tok.encode(text).ids; self.ids += t; self.mine += [mine] * len(t)

    def read(self):
        for h in self.w.history[self.seen:]:
            if h["who"] != "agent": self.add(heard(h))
        self.seen = len(self.w.history)
        if not self.w.over: self.add("agent:")

    def act(self, text, tokens=None):
        """text: what the model wrote, up to the end of the line."""
        if tokens is None: self.add(" " + text + "\n", True)
        else: self.ids += tokens; self.mine += [True] * len(tokens)
        self.w.step(action(text)); self.read()


def shown(tok, case):
    """A call done right by `careful`, as text to learn from."""
    c, noted = Call(tok, case), False
    while not c.w.over:
        sees = c.w.look(); n = "" if noted else note(sees); noted = noted or bool(n); c.act(n + line(agents.careful(sees)))
    return c


# --- the model
class Small(nn.Module):
    """A layer that stays as it is, plus a small part that learns (LoRA)."""
    def __init__(self, layer, r=16): super().__init__(); self.layer, self.down, self.up = layer, nn.Linear(layer.in_features, r, bias=False), nn.Linear(r, layer.out_features, bias=False); nn.init.normal_(self.down.weight, std=1 / r); nn.init.zeros_(self.up.weight)
    def fold(self, on):
        """While it answers, the learned part is added into the layer, which is faster. The layer's own numbers wait in normal memory."""
        w = self.layer.weight
        if on: self.kept = w.data.cpu() if not hasattr(self, "kept") else self.kept; w.data += (self.up.weight @ self.down.weight * 2).to(w.dtype)
        else: w.data.copy_(self.kept)
        self.folded = on
    folded = False
    def forward(self, x): return self.layer(x) if self.folded else self.layer(x) + F.linear(F.linear(x, self.down.weight.to(x.dtype)), self.up.weight.to(x.dtype)) * 2


def load(folder):
    from safetensors.torch import load_file
    from tokenizers import Tokenizer
    from transformers import Qwen3Config, Qwen3ForCausalLM
    c = json.loads((Path(folder) / "config.json").read_text(encoding="utf-8"))
    def find(x): return x if isinstance(x, dict) and x.get("model_type") == "qwen3" else next((r for v in (x.values() if isinstance(x, dict) else ()) if (r := find(v))), None)
    c = {k: v for k, v in find(c).items() if k not in ("architectures", "dtype", "torch_dtype")}; w = {}
    for f in Path(folder).glob("*.safetensors"): w |= {k.replace("model.language_model.", "model."): v for k, v in load_file(f).items() if "audio" not in k and "multi_modal" not in k}
    with torch.device("meta"): m = Qwen3ForCausalLM(Qwen3Config(**c, attn_implementation="sdpa"))
    if "lm_head.weight" not in w: w["lm_head.weight"] = w["model.embed_tokens.weight"]
    missing = [k for k in m.state_dict() if k not in w]; assert not missing, missing[:5]
    m.load_state_dict({k: w[k].to(torch.bfloat16) for k in m.state_dict()}, assign=True); m.model.rotary_emb = type(m.model.rotary_emb)(m.config); m.requires_grad_(False)
    for l in m.model.layers:
        for part, names in ((l.self_attn, ("q_proj", "k_proj", "v_proj", "o_proj")), (l.mlp, ("gate_proj", "up_proj", "down_proj"))):
            for n in names: setattr(part, n, Small(getattr(part, n)))
    m.to(GPU); m.activation_checkpointing_enable(activation_checkpointing_kwargs=dict(use_reentrant=False)); m.enable_input_require_grads()
    return Tokenizer.from_file(str(Path(folder) / "tokenizer.json")), m


def small(m): return {n: p for n, p in m.named_parameters() if p.requires_grad}


def logp(m, calls):
    """→ for each call, the log-probability of every token the model wrote."""
    n = min(LONGEST, max(len(c.ids) for c in calls)); ids = torch.zeros(len(calls), n, dtype=torch.long); on, mine = torch.zeros_like(ids), torch.zeros_like(ids, dtype=torch.bool)
    for i, c in enumerate(calls): k = min(n, len(c.ids)); ids[i, :k] = torch.tensor(c.ids[:k]); on[i, :k] = 1; mine[i, :k] = torch.tensor(c.mine[:k])
    ids, on, mine = ids.to(GPU), on.to(GPU), mine.to(GPU); h = m.model(input_ids=ids, attention_mask=on, use_cache=False).last_hidden_state[:, :-1]; at = mine[:, 1:]
    p = -F.cross_entropy(m.lm_head(h[at]).float(), ids[:, 1:][at], reduction="none"); return p.split(at.sum(1).tolist())


class Fast:
    """The same model, written out for answering many calls at once. The card records one step and replays it as a whole, because launching
    its 1,900 small parts one by one takes ten times longer than the work. Every call has its own place in the memory of what was read."""
    def __init__(self, m, rows, most=LONGEST // 2):
        self.m, self.rows, self.most, c = m, rows, most, m.config; self.H, self.G, self.D = c.num_attention_heads, c.num_key_value_heads, c.head_dim
        self.K, self.V = (torch.zeros(len(m.model.layers), rows, self.G, most, self.D, dtype=torch.bfloat16, device=GPU) for _ in range(2))
        turn = torch.arange(most, device=GPU)[:, None] / c.rope_parameters["rope_theta"] ** (torch.arange(0, self.D, 2, device=GPU) / self.D); turn = torch.cat([turn, turn], -1); self.cos, self.sin = turn.cos().bfloat16(), turn.sin().bfloat16()
        self.at, self.row, self.tapes = torch.arange(most, device=GPU), torch.arange(rows, device=GPU)[:, None], {}

    def step(self, ids, pos, last):
        B, T, H, G, D = *ids.shape, self.H, self.G, self.D; x = self.m.model.embed_tokens.weight[ids]; cos, sin = self.cos[pos][:, None], self.sin[pos][:, None]; each = H // G
        norm = lambda n, x: F.rms_norm(x, (x.shape[-1],), n.weight, 1e-6); spin = lambda x: x * cos + torch.cat([-x[..., D // 2:], x[..., :D // 2]], -1) * sin
        see = (self.at <= pos[:, :, None])[:, None, None].expand(B, 1, each, T, self.most).reshape(B, 1, each * T, self.most)
        for i, l in enumerate(self.m.model.layers):
            y, a = norm(l.input_layernorm, x), l.self_attn; q, k, v = (f.layer(y).view(B, T, -1, D) for f in (a.q_proj, a.k_proj, a.v_proj)); q, k = spin(norm(a.q_norm, q).transpose(1, 2)), spin(norm(a.k_norm, k).transpose(1, 2))
            self.K[i][self.row, :, pos] = k.transpose(1, 2); self.V[i][self.row, :, pos] = v
            y = F.scaled_dot_product_attention(q.reshape(B, G, each * T, D), self.K[i], self.V[i], attn_mask=see).reshape(B, H, T, D).transpose(1, 2).reshape(B, T, H * D); x = x + a.o_proj.layer(y)
            y, f = norm(l.post_attention_layernorm, x), l.mlp; x = x + f.down_proj.layer(F.silu(f.gate_proj.layer(y)) * f.up_proj.layer(y))
        return F.linear(norm(self.m.model.norm, x[self.row[:, 0], last]), self.m.lm_head.weight).float()

    def play(self, ids, pos, last):
        T = ids.shape[1]
        if T not in self.tapes:
            slots = [x.to(GPU) for x in (ids, pos, last)]; self.step(*slots); torch.cuda.synchronize(); tape = torch.cuda.CUDAGraph()
            with torch.cuda.graph(tape): out = self.step(*slots)
            self.tapes[T] = tape, slots, out
        tape, slots, out = self.tapes[T]
        for a, b in zip(slots, (ids, pos, last)): a.copy_(b)
        tape.replay(); return out

    def feed(self, new, fed, block=24):
        """new: for each call the tokens it has not read, some none. fed: how many it has read. → what may come next"""
        n = max(map(len, new)); out = None
        for s in range(0, n, block if n > 1 else 1):
            T = block if n > 1 else 1; ids, pos = torch.zeros(self.rows, T, dtype=torch.long), torch.zeros(self.rows, T, dtype=torch.long); last, here = torch.zeros(self.rows, dtype=torch.long), torch.zeros(self.rows, dtype=torch.bool)
            for i in range(self.rows):
                r = new[i][s:s + T] if i < len(new) else []; f = fed[i] if i < len(fed) else 0
                pos[i] = torch.arange(f, f + T).clamp(max=self.most - 1)
                if r: ids[i, :len(r)] = torch.tensor(r); last[i] = len(r) - 1; here[i] = s + T >= len(new[i]); fed[i] += len(r)
            x = self.play(ids, pos, last); here = here.to(GPU)[:, None]; out = x.clone() if out is None else torch.where(here, x, out)
        return out


@torch.no_grad()
def take(m, tok, calls, heat=0.0, batch=16, most=60):
    """The model answers all these calls, several at once. What it has read stays in its memory, so every turn reads only what is new."""
    end = tok.token_to_id("\u010a"); ends = take.__dict__.setdefault("ends", {i for i in range(tok.get_vocab_size()) if "\n" in tok.decode([i])}); parts = [x for x in m.modules() if isinstance(x, Small)]; [x.fold(True) for x in parts]
    fast, waiting, b, fed = Fast(m, batch), list(calls), [], []; pick = lambda x: (x.argmax(-1) if not heat else torch.multinomial(torch.softmax(x / heat, -1), 1)[:, 0]).tolist()
    room = lambda c: not c.w.over and len(c.ids) < fast.most - 100
    while True:
        for i in range(batch):  # a finished call makes room for the next one
            if (i >= len(b) or not room(b[i])) and waiting:
                c = waiting.pop(0)
                if i < len(b): b[i], fed[i] = c, 0
                else: b.append(c); fed.append(0)
        open_ = live = {i for i, c in enumerate(b) if room(c)}
        if not live: break
        open_, wrote = set(live), [[] for _ in b]; t = pick(fast.feed([c.ids[f:] if i in live else [] for i, (c, f) in enumerate(zip(b, fed))], fed))
        while True:
            for i in list(open_):
                wrote[i].append(t[i])
                if t[i] in ends or len(wrote[i]) >= most: open_.discard(i)
            if not open_: break
            t = pick(fast.feed([[t[i]] if i in open_ else [] for i in range(len(b))], fed))
        for i in live:
            if wrote[i][-1] not in ends: wrote[i].append(end)
            b[i].act(tok.decode(wrote[i]).split("\n")[0].strip(), wrote[i])
    del fast; [x.fold(False) for x in parts]; torch.cuda.empty_cache(); return calls


def exam(m, tok, secret, pairs, heat=0.0):
    keys = cases.exam(secret, pairs); calls = take(m, tok, [Call(tok, c) for _, c in keys], heat); rows = [(k, *grade.grade(c.w)) for (k, _), c in zip(keys, calls)]
    s = grade.score(rows); s["harm"] = sum(bool(c.w.done) and not (r[2].get("right_result") and r[2].get("clear_yes")) for c, r in zip(calls, rows)); s["failed"] = dict(Counter(k for _, _, c in rows for k, v in c.items() if not v)); s["sample"] = [tok.decode(c.ids) for c in calls[:3]]
    return s


def practice(secret, n, kind, side): return cases.make(secret, n, side, kind, random.choice(cases.TWINS[kind]), exam=False)


def step(m, opt, rate):
    for g in opt.param_groups: g["lr"] = rate
    nn.utils.clip_grad_norm_(small(m).values(), 1.0); opt.step(); opt.zero_grad(set_to_none=True)


def read(m, tok, opt, secret, until, say, group=8, batch=4):
    """It reads calls done right. No score yet."""
    n, t0 = 0, time.time()
    while time.time() < until:
        m.train(); done = (time.time() - t0) / (until - t0); calls = sorted((shown(tok, practice(secret, n + i, KINDS[(n + i) % 12], random.randrange(2))) for i in range(group)), key=lambda c: len(c.ids)); total = sum(sum(c.mine) for c in calls); L = 0
        for i in range(0, group, batch): loss = -torch.cat(logp(m, calls[i:i + batch])).sum() / total; loss.backward(); L += loss.item()
        step(m, opt, 3e-4 * min(1, (n + group) / 200) * (.1 + .9 * (1 + math.cos(math.pi * min(1, done))) / 2)); n += group
        if n % 400 == 0: say(f"read {n} calls, loss {L:.4f}")
    return n


def earn(m, tok, opt, secret, until, say, same=4, different=6):
    """It takes calls itself. Of several tries at one call, it does more of what passed and less of what did not. Kinds it fails come up more often."""
    n, k, rate = 0, 0, {d: .5 for d in KINDS}
    while time.time() < until:
        want = random.choices(KINDS, [1.1 - rate[d] for d in KINDS], k=different); chosen = [practice(secret, k + i, d, random.randrange(2)) for i, d in enumerate(want)]; k += different
        calls = take(m, tok, [Call(tok, c) for c in chosen for _ in range(same)], heat=1.0); won = [float(grade.grade(c.w)[0]) for c in calls]; n += len(calls); learn = []
        for i, d in enumerate(want):
            w = won[i * same:(i + 1) * same]; mean = sum(w) / same; rate[d] += .15 * (mean - rate[d])
            if 0 < mean < 1: learn += [(c, x - mean) for c, x in zip(calls[i * same:(i + 1) * same], w)]
        if learn:
            m.train(); learn.sort(key=lambda x: len(x[0].ids))
            for i in range(0, len(learn), 4):
                b = learn[i:i + 4]; ps = logp(m, [c for c, _ in b]); (-sum(a * p.sum() for p, (_, a) in zip(ps, b)) / (len(learn) * 100)).backward()
            step(m, opt, 5e-5)
        if k % (different * 10) == 0: say(f"took {n} calls, passes {sum(rate.values()) / 12:.0%}, weakest {min(rate, key=rate.get)} {min(rate.values()):.0%}")
    return n


def report():
    """TRAINING_LM.md, from the saved run."""
    R = json.loads((HERE / "runs/lm.json").read_text(encoding="utf-8")); S = R["stages"]; first, last = S[0], S[-1]
    out = ["# Can a small language model learn the job here?", "", "Made by `python -m refund_world.train_lm`, in one run on a laptop graphics card with 4 GB. The model has 0.75 billion numbers, and 10 million of them learn. It is the language half of Maya Transcribe, the open model Saboot listens with.", "",
           "It gets no rules and no word lists. It sees only the call as text: what the customer says and what the records say.", "",
           "1. **Reading.** It reads practice calls done right by `careful`.", "2. **Learning from the score.** It takes practice calls itself, four tries at each. It does more of what passed and less of what did not. It is told only pass or fail.", "",
           f"Every row is the same exam of {last['calls_of']} new calls. Practice shares no customers and no sentences with it.", "",
           "| | Practice calls so far | Calls passed | Pairs passed | Weakest decision | Calls where it moved money or goods wrongly | Passes the exam |", "|---|---|---|---|---|---|---|"]
    out += [f"| {s['name'].capitalize()} | {s['calls_practised']:,} | {s['calls']} of {s['calls_of']} | {s['pairs']} of {s['of']} | {s['score']:.0%} | {s['harm']} | {'yes' if s['passed'] else 'no'} |" for s in S]
    out += ["", "Pairs passed for each kind of decision:", "", "| Kind | " + " | ".join(s["name"].capitalize() for s in S) + " |", "|---" * (len(S) + 1) + "|"] + [f"| `{d}` | " + " | ".join(f"{s['kinds'][d][0]} of {s['kinds'][d][1]}" for s in S) + " |" for d in KINDS]
    notes = HERE / "runs/lm_notes.md"
    if notes.exists(): out += ["", notes.read_text(encoding="utf-8").strip()]
    out += ["", f"Every number is in [runs/lm.json](runs/lm.json). Seal of the exam: `{R['seal'][:16]}…`"]
    (HERE / "TRAINING_LM.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n"); print("\n".join(out))


def main():
    if sys.argv[1:] == ["report"]: return report()
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("--hours", type=float, default=1.5); a.add_argument("--share", type=float, default=.4, help="part of the time for reading"); a.add_argument("--pairs", type=int, default=4); a.add_argument("--out", default="lm"); a.add_argument("--keep"); a.add_argument("--start"); a = a.parse_args(); t = time.time()
    say = lambda s: print(f"{(time.time() - t) / 60:6.1f} min  {s}", flush=True); tok, m = load(a.model); secret, test = secrets.token_bytes(32), secrets.token_bytes(32); R = dict(seal=hashlib.sha256(test).hexdigest(), stages=[])
    if a.start: m.load_state_dict(torch.load(a.start, weights_only=True), strict=False)
    opt = torch.optim.AdamW(small(m).values(), lr=1e-4, weight_decay=0); say(f"{sum(p.numel() for p in small(m).values()):,} numbers learn, {sum(p.numel() for p in m.parameters()):,} in all")
    def check(name, calls, pairs=a.pairs):
        s = exam(m, tok, test, pairs); R["stages"].append(dict(name=name, calls_practised=calls, minutes=round((time.time() - t) / 60, 1), **s)); say(f"EXAM {name}: calls {s['calls']}/{s['calls_of']}, pairs {s['pairs']}/{s['of']}, weakest {s['score']:.0%} {s['weakest']}, harm {s['harm']}, passed {s['passed']}, failed {s['failed']}, {s['kinds']}")
        (HERE / "runs").mkdir(exist_ok=True); (HERE / f"runs/{a.out}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
        if a.keep: torch.save({k: v.detach().cpu() for k, v in small(m).items()}, f"{a.keep}.{len(R['stages']) - 1}")
    check("before", 0); n = read(m, tok, opt, secret, time.time() + a.hours * 3600 * a.share, say); check("after reading", n)
    if a.share < 1: opt = torch.optim.AdamW(small(m).values(), lr=5e-5, weight_decay=0); k = earn(m, tok, opt, secret + b"own", time.time() + a.hours * 3600 * (1 - a.share), say); check("after learning from the score", n + k)
    say(f"most memory {torch.cuda.max_memory_allocated() / 1e9:.1f} GB")


if __name__ == "__main__": sys.stdout.reconfigure(encoding="utf-8"); main()
