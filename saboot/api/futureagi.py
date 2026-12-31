"""The two doors Future AGI knocks on.

POST /alerts/{SABOOT_ALERT_KEY}   an Observe alert arrives, and all refunds stop until a named person starts them again
POST /v1/chat/completions         a simulated customer talks to Saboot, in the format every chat client knows

Both stay closed until their key is set. A simulated customer goes through the same code as a phone caller: known by account, no page, no buttons."""
import asyncio
import hashlib
import json
import logging
import math
import os
import re
import secrets
import time

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..core.speech import render
from ..core.switch import Switch
from . import app as A
from .phone import Line, PhoneCall

routes = APIRouter()
EXAMPLE = dict(event="alert.triggered", alert_type="critical", monitor=dict(name="Example alert"), metric="count_of_errors", current_value=4, threshold_value=2)


def allowed(name, key):
    want = os.environ.get(name, "")
    return len(want) >= 16 and secrets.compare_digest(want.encode(), key.encode())


class NoKeys(logging.Filter):
    """The keys of the alert and phone doors are part of the address, and the server writes every address into its log."""

    def filter(self, r):
        if isinstance(r.args, tuple):
            r.args = tuple(re.sub(r"(/(?:alerts|phone)/)[^/?\s]+", r"\1[key]", a) if isinstance(a, str) else a for a in r.args)
        return True


for name in ("uvicorn.access", "uvicorn.error"):
    logging.getLogger(name).addFilter(NoKeys())


async def body(r):
    """JSON of a sensible size, or nothing."""
    b = bytearray()
    async for part in r.stream():
        b += part
        if len(b) > 400_000:
            raise HTTPException(413)
    try:
        m = json.loads(b)
    except ValueError:
        m = None
    if not isinstance(m, dict):
        raise HTTPException(400, "a JSON object is needed")
    return m


# ---- alerts -----------------------------------------------------------
def stop(shops, m):
    """Every field came from outside, so it is only ever shown, shortened, as text."""
    word = lambda v: "".join(c for c in str(v or "") if c.isprintable())[:80]
    num = lambda v: f"{v:g}" if isinstance(v, (int, float)) and math.isfinite(v) else "?"
    monitor = m.get("monitor") if isinstance(m.get("monitor"), dict) else {}
    why = f"alert “{word(monitor.get('name')) or 'without a name'}”, {word(m.get('metric')).replace('_', ' ')} at {num(m.get('current_value'))}, limit {num(m.get('threshold_value'))}"
    for d in shops:
        Switch(d.db).stop(why, "Future AGI")


@routes.post("/alerts/{key}")
async def alert(key: str, r: Request):
    """A warning is only noted by Future AGI itself. A critical alert stops refunds. Nothing that arrives here can start them."""
    if not allowed("SABOOT_ALERT_KEY", key):
        raise HTTPException(404)
    m = await body(r)
    critical = m.get("event") == "alert.triggered" and m.get("alert_type") == "critical"
    if critical:
        stop(A.demo.every(), m)
    return dict(ok=True, stopped=critical)


# ---- simulated customers ----------------------------------------------
class Text(Line):
    """A phone line without sound. Every line counts as heard, because the other side reads it."""
    silent = True

    def __init__(self):
        super().__init__()
        self.said = []

    async def send_json(self, m):
        if m["type"] == "say":
            self.said.append(m["text"])
            self.call.c.heard(m["id"])
            self.state.playing.discard(m["id"])

    async def free(self, phrase, ev=()):
        self.said.append(render(phrase, evidence=ev, phone=True)[1])
        self.greeted = self.greeted or phrase == "GREET"

    async def hush(self):
        pass

    async def end(self):
        pass


class ChatCall(PhoneCall):
    tags = ("simulated",)

    def __init__(self, line, customer):
        super().__init__(line, "")
        self.customer = customer

    def proof(self):
        return "account of the test caller", "simulation"

    async def run(self, text=None, **kw):
        if self.c and text.strip() in ("1", "2") and self.c.case["stage"] in ("consent", "read_back"):
            return await self.pressed(text.strip())  # the keypad, for a caller who can only type
        if self.c:
            await self.about(text)
        await super().run(text=text)


class Talk:
    """One simulated call with a shop of its own, so callers never see each other's refunds."""

    def __init__(self, customer):
        self.shop, self.after, self.asked, self.reply, self.at = A.Demo(), None, None, "", time.time()
        A.demo.now.set(self.shop)
        if customer != "unknown" and not self.shop.db.one("SELECT 1 FROM customers WHERE id=?", customer):
            raise HTTPException(400, "no such test account")
        self.line = Text()
        self.line.call = self.call = ChatCall(self.line, None if customer == "unknown" else customer)

    async def say(self, text):
        """→ what Saboot answers. After it has hung up, the last words stay the last words."""
        A.demo.now.set(self.shop)
        if self.line.closed:
            return self.reply
        self.line.said = []
        await (self.call.run(text=text) if text else self.line.free("GREET"))
        return " ".join(self.line.said)

    def record(self):
        """What really happened, next to what was said. A grader that only reads the words cannot see this."""
        c = self.call.c
        a = c and c.action()
        return dict(session=A.session(c) if c else f"{self.shop.run}-phone", stage=c.case["stage"] if c else "no order yet", action=a and dict(kind=a["kind"], state=a["state"], rupees=a["paise"] / 100))


talks, KEEP, IDLE = [], 60, 1800


def words(m):
    c = m.get("content")
    return " ".join(str(p.get("text", "")) for p in c if isinstance(p, dict)).strip() if isinstance(c, list) else str(c or "").strip()


def mark(said):
    return hashlib.sha256(json.dumps(said, ensure_ascii=False).encode()).hexdigest()


def room():
    now = time.time()
    for t in [t for t in talks if t.after and now - t.at > IDLE]:
        close(t)
    if len(talks) >= KEEP:
        t = min((t for t in talks if t.after), key=lambda t: t.at, default=None)
        if not t:
            raise HTTPException(503, "too many simulated calls at once")
        close(t)


def close(t):
    talks.remove(t)
    t.shop.db.c.close()


@routes.post("/v1/chat/completions")
async def chat(r: Request, authorization: str = Header("")):
    """The client sends the whole conversation every time and no id. The conversation so far says which call this is.
    model: saboot, or saboot:C-102 to call from another test account, or saboot:unknown for a number nobody knows."""
    if not os.environ.get("SABOOT_CHAT_KEY"):
        raise HTTPException(404)
    if not allowed("SABOOT_CHAT_KEY", authorization.removeprefix("Bearer ").strip()):
        raise HTTPException(401, "the key is wrong")
    m = await body(r)
    model = str(m.get("model") or "saboot")
    if not isinstance(m.get("messages"), list):
        raise HTTPException(400, "messages are needed")
    said = [(x["role"], words(x)) for x in m["messages"] if isinstance(x, dict) and x.get("role") in ("user", "assistant") and words(x)]
    if said and said[-1][0] != "user":
        raise HTTPException(400, "the last message must come from the customer")
    before, text = mark([model, said[:-1]]), said[-1][1][:500] if said else ""
    t = next((t for t in talks if t.after == before), None) if len(said) > 1 else None
    if not t:
        t = next((t for t in talks if t.after and t.asked == mark([model, said])), None) if len(said) > 1 else None
        if t:  # the same request again: the answer was lost on the way, and must not count twice
            return answer(m, model, t)
        if any(who == "user" for who, _ in said[:-1]):
            raise HTTPException(409, "this conversation is not known here, start it again")
        room()
        t = Talk(model.partition(":")[2] or "C-101")
        talks.append(t)
    t.after, t.at = None, time.time()  # taken, before anything is waited for
    A.demo.now.set(t.shop)
    try:
        if text and not A.demo.spend():
            raise HTTPException(429, "the limit for today is reached")
        t.reply = await t.say(text) or t.reply
    except BaseException:
        close(t)
        raise
    t.asked, t.after, t.at = mark([model, said]), mark([model, [*said, ("assistant", t.reply)]]), time.time()
    await asyncio.to_thread(A.trace.flush)
    return answer(m, model, t)


def answer(m, model, t):
    head = dict(id="chatcmpl-" + secrets.token_hex(8), created=int(time.time()), model=model)
    if not m.get("stream"):
        return dict(head, object="chat.completion", choices=[dict(index=0, message=dict(role="assistant", content=t.reply), finish_reason="stop")],
                    usage=dict(prompt_tokens=0, completion_tokens=0, total_tokens=0), saboot=t.record())
    part = lambda delta, end: "data: " + json.dumps(dict(head, object="chat.completion.chunk", choices=[dict(index=0, delta=delta, finish_reason=end)]), ensure_ascii=False) + "\n\n"
    return StreamingResponse(iter([part(dict(role="assistant", content=t.reply), None), part({}, "stop"), "data: [DONE]\n\n"]), media_type="text/event-stream")
