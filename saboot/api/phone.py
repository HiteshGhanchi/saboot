"""Phone calls. A caller speaks, the same Session as on the page answers, and there is no screen on the other side.

Two ways in:
  /phone/<key>       websocket used by phone companies: Exotel (AgentStream Voicebot) and Twilio (Media Streams)
  SABOOT_EXCHANGE    a local port for Asterisk, the open-source phone exchange (AudioSocket). Free, see docs/PHONE.md"""
import asyncio
import base64
import difflib
import io
import json
import os
import secrets
import struct
import time
import wave
from collections import deque
from types import SimpleNamespace
from urllib.parse import parse_qs

import numpy as np
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from ..core import callers, hearing
from ..core.controller import Controller
from ..core.speech import render
from ..sim.seed import NAMES
from . import app as A

routes = APIRouter()
AHEAD = .3  # seconds of sound sent before it is needed. More would keep playing after the caller interrupts
TRIES = 3


# ---- sound ------------------------------------------------------------
def _ulaw_table():
    u = ~np.arange(256) & 0xFF
    v = (((u & 0x0F) << 3) + 0x84 << ((u & 0x70) >> 4)) - 0x84
    return np.where(u & 0x80, -v, v).astype("<i2")


ULAW = _ulaw_table()


def from_ulaw(b):
    return ULAW[np.frombuffer(b, np.uint8)].tobytes()


def to_ulaw(pcm):
    x = np.frombuffer(pcm, "<i2").astype(np.int32)
    a = np.minimum(np.abs(x), 32635) + 0x84
    e = np.floor(np.log2(a)).astype(np.int32) - 7
    return (~(np.where(x < 0, 0x80, 0) | e << 4 | a >> e + 3 & 0x0F) & 0xFF).astype(np.uint8).tobytes()


def for_phone(wav, rate):
    """One spoken line at the phone's sample rate. The whole line is known, so the cut-off can be exact."""
    with wave.open(io.BytesIO(wav)) as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64)
    n = round(len(x) * rate / sr)
    y = np.fft.irfft(np.fft.rfft(x)[:n // 2 + 1], n) * n / len(x)
    return np.clip(y, -32768, 32767).astype("<i2").tobytes()


class Double:
    """8 kHz to 16 kHz for sound that arrives in small pieces, without clicks between them."""
    t = np.arange(-23, 24)
    H = np.sinc(t / 2) * np.hamming(47)

    def __init__(self):
        self.tail = np.zeros(46)

    def feed(self, pcm):
        x = np.frombuffer(pcm, "<i2")
        y = np.zeros(2 * len(x))
        y[::2] = x
        y = np.concatenate([self.tail, y])
        self.tail = y[-46:]
        return np.clip(np.convolve(y, self.H, "valid"), -32768, 32767).astype("<i2").tobytes()


# ---- one phone line ---------------------------------------------------
class Line:
    """Stands where the page's websocket stands: it gets the same messages and turns them into sound.
    A line counts as heard only when the caller's phone has played all of it."""
    rate = 8000

    def __init__(self):
        self.state = SimpleNamespace(playing=set(), since=time.monotonic(), talking=False, asked=0)
        self.out, self.wake, self.waiting, self.until = deque(), asyncio.Event(), set(), 0.
        self.more = self.skip = self.closed = False
        self.up, self.call, self.greeting, self.greeted = Double(), None, None, False

    async def send_json(self, m):
        if self.closed:
            raise RuntimeError("the call has ended")
        if m["type"] == "stop":
            await self.hush()
        elif m["type"] == "limit":
            await self.free("CLOSE.limit")
        elif m["type"] == "say":
            self.more = not m["last"]
            if self.skip or not m["audio"]:  # the caller spoke over this answer, or there is no sound: either way it was not heard
                self.state.playing.discard(m["id"])
                self.skip = self.skip and self.more
                return
            self.put(m["id"], base64.b64decode(m["audio"]))

    def put(self, id_, wav):
        pcm, step = for_phone(wav, self.rate), self.rate // 5  # 100 ms, which is what Exotel asks for
        pcm += b"\0" * (-len(pcm) % step)
        self.out += [pcm[i:i + step] for i in range(0, len(pcm), step)] + [id_]
        self.waiting.add(id_)
        self.state.playing.add(id_)
        self.wake.set()

    async def free(self, phrase, ev=()):
        """Lines before an order is known. They belong to no case, so only what claims nothing about an order may be said here."""
        wav = await asyncio.to_thread(A.voice["speaker"].say, render(phrase, evidence=ev, phone=True)[0])
        id_ = -secrets.randbits(40) - 1
        self.put(id_, wav)
        return id_

    async def hush(self):
        """What was cut off is forgotten, because Twilio reports it as played and Exotel does not report it at all."""
        self.out.clear()
        self.waiting.clear()
        self.state.playing.clear()
        self.until, self.skip = 0., self.more
        await self.clear()

    def heard(self, id_):
        if id_ in self.waiting:
            self.waiting.discard(id_)
            self.state.playing.discard(id_)
            self.state.since = time.monotonic()
            self.greeted = self.greeted or id_ == self.greeting
            if id_ > 0 and self.call.c:
                self.call.c.heard(id_)

    async def play(self):
        while True:
            if not self.out:
                self.wake.clear()
                await self.wake.wait()
            x, now = self.out.popleft(), time.monotonic()
            if isinstance(x, int):
                await self.mark(x, max(0, self.until - now))
                continue
            self.until = max(self.until, now) + len(x) / 2 / self.rate
            await self.sound(x)
            await asyncio.sleep(max(0, self.until - time.monotonic() - AHEAD))

    async def said_all(self):
        for _ in range(80):
            if not self.state.playing:
                return
            await asyncio.sleep(.25)

    async def listen(self, pcm):
        await self.call.sound(self.up.feed(pcm) if self.rate == 8000 else pcm)

    async def close(self, code=1000):
        self.closed = True
        await self.end()


class Company(Line):
    """Exotel and Twilio send the same events. Exotel writes stream_sid and plain samples, Twilio streamSid and µ-law."""

    def __init__(self, ws, start):
        super().__init__()
        self.ws, self.twilio = ws, "streamSid" in start
        self.sid = {"streamSid": start["streamSid"]} if self.twilio else {"stream_sid": start["stream_sid"]}
        self.rate = 8000 if self.twilio else int(start["start"].get("media_format", {}).get("sample_rate") or 8000)

    async def send(self, event, **kw):
        await self.ws.send_json(dict(event=event, **self.sid, **kw))

    async def sound(self, pcm):
        await self.send("media", media=dict(payload=base64.b64encode(to_ulaw(pcm) if self.twilio else pcm).decode()))

    async def mark(self, id_, left):
        await self.send("mark", mark=dict(name=str(id_)))

    async def clear(self):
        await self.send("clear")

    async def end(self):
        try:
            await self.ws.close()
        except (RuntimeError, WebSocketDisconnect):
            pass

    async def run(self):
        while True:
            m = json.loads(await self.ws.receive_text())
            if m["event"] == "media":
                b = base64.b64decode(m["media"]["payload"])
                await self.listen(from_ulaw(b) if self.twilio else b)
            elif m["event"] == "mark":
                self.heard(int(m["mark"]["name"]))
            elif m["event"] == "dtmf":
                await self.call.key(str(m["dtmf"]["digit"]))
            elif m["event"] == "stop":
                return


class Exchange(Line):
    """Asterisk's AudioSocket: one byte for the kind, two for the length, then the content. It plays what it gets at once."""
    END, ID, KEY, SOUND = 0x00, 0x01, 0x03, 0x10

    def __init__(self, reader, writer):
        super().__init__()
        self.r, self.w = reader, writer

    async def sound(self, pcm):
        for i in range(0, len(pcm), 320):
            self.w.write(struct.pack(">BH", self.SOUND, len(pcm[i:i + 320])) + pcm[i:i + 320])
        await self.w.drain()

    async def mark(self, id_, left):
        asyncio.get_running_loop().call_later(left, self.heard, id_)

    async def clear(self):
        pass  # at most AHEAD seconds are on their way

    async def end(self):
        try:
            self.w.write(struct.pack(">BH", self.END, 0))
            await self.w.drain()
        except ConnectionError:
            pass
        self.w.close()

    async def run(self):
        while True:
            kind, n = struct.unpack(">BH", await self.r.readexactly(3))
            b = await self.r.readexactly(n)
            if kind == self.SOUND:
                await self.listen(b)
            elif kind == self.KEY:
                await self.call.key(b.decode("ascii", "ignore"))
            elif kind != self.ID:
                return


# ---- the call ---------------------------------------------------------
def named(text, orders, near=False):
    """The orders whose item the caller named. near also accepts a slightly misheard name."""
    said, out = hearing.words(text), []
    for o in orders:
        names = hearing.W(NAMES.get(o["item"], "") + " " + o["item_say"].split()[-1])
        if any(w in names or near and len(w) > 3 and difflib.get_close_matches(w, names, 1, .8) for w in said):
            out.append(o)
    return out


def find_order(text, orders):
    """The one order this is about, or None. An item name, or the last digits of the order number."""
    for found in (named(text, orders), named(text, orders, near=True)):
        if found:
            return found[0] if len(found) == 1 else None
    digits = "".join(w if w.isdigit() else str(hearing.N[w]) for w in hearing.words(text) if w.isdigit() or w in hearing.N)
    return by_digits(digits, orders) or next((o for v in hearing.values(text) if (o := by_digits(str(v), orders))), None)


def by_digits(d, orders):
    found = [o for o in orders if len(d) >= 3 and o["id"].endswith(d[-5:])]
    return found[0] if len(found) == 1 else None


def only_name(text, order):
    return all(named(w, [order], near=True) or w in SMALL for w in hearing.words(text))


SMALL = hearing.W("मेरा मेरी मेरे एक वो वह यह है हैं का की के में बारे हेलो हैलो जी हाँ ऑर्डर order बताओ बताइए बताना batao bataiye batana ठीक theek तो to hello mera meri ka ki ke baare mein hai wala वाला वाली")


class PhoneCall(A.Session):
    """First finds out which order the caller means, then works like a call on the page."""

    def __init__(self, line, caller):
        self.ws, self.caller, self.id, self.c = line, caller, None, None
        self.lock, self.work, self.held, self.seg, self.buf, self.watching = asyncio.Lock(), None, b"", None, b"", None
        self.keys, self.lost, self.jobs = "", 0, set()
        # the calling app on your own Wi-Fi signs in with a password, so it stands for one account
        self.customer = os.environ.get("SABOOT_APP_ACCOUNT", "C-101") if isinstance(line, Exchange) else callers.account(A.demo.db, caller)

    def orders(self):
        """Only the orders of the account this number belongs to. Another customer's order sounds the same as one that does not exist."""
        return A.demo.db.all("SELECT * FROM orders WHERE customer_id=? ORDER BY placed_at DESC", self.customer) if self.customer else []

    def proof(self):
        """What says who is calling, and who says it."""
        return ("signed-in calling app", "exchange") if isinstance(self.ws, Exchange) else ("number on the account", "phone company")

    async def open(self, order):
        """Picks up the caller's open case for this order, or starts one."""
        db = A.demo.db
        assert order["customer_id"] == self.customer
        old = db.one("SELECT id FROM cases WHERE order_id=? AND stage!='closed' ORDER BY id DESC", order["id"])
        c = Controller(db, A.demo.gw, case_id=old["id"]) if old else Controller(db, A.demo.gw, order_id=order["id"])
        if not c.case["data"].get("token"):
            c.put(token=secrets.token_urlsafe(18))
        if self.id in A.demo.live and A.demo.live[self.id] is self.ws:
            del A.demo.live[self.id]
        before = A.demo.live.get(c.id)
        self.c, self.id = c, c.id
        c.put(channel="phone")
        c.fact("caller", *self.proof(), "reported")
        A.demo.live[c.id] = self.ws
        if before and before is not self.ws:
            await before.close(4409)
        c.refunds.reconcile()
        if not old:
            id_ = c.say("GREET")["id"]  # it was spoken before the case existed
            if self.ws.greeted:
                c.heard(id_)
        await A.deliver(c.id, [c.say("FACT.order", ["orders.id"])])

    async def carry_on(self):
        """The caller named the item and nothing else, or came back to a question that is still open."""
        c = self.c
        await A.deliver(self.id, A.act(c, "[order found]", lambda: [c.nudge()] if c.case["stage"] in ("consent", "read_back") else c.greet() if c.action() else [c.say("ASK.topic")]))

    async def run(self, text=None, pcm=None, heard=None):
        if self.c:
            return await super().run(text, pcm, heard)
        with A.trace.turn(f"{A.demo.run}-phone", "caller", hearing.hide(text or "[speech]"), ["voice" if pcm is not None else "typed", "phone", *self.tags]) as s:
            text, by = await A.voice["ears"].hear(pcm) if pcm is not None else (text, "typed")
            text = hearing.hide(hearing.tidy(text or ""))
            order = find_order(text, self.orders())
            s.set(input__value=text, saboot__listener=by, saboot__caller_known=bool(self.customer))
            s.out(order["id"] if order else "no order found")
        if not text:
            self.held = b""
            return
        if hearing.danger(text):
            self.held = b""
            await self.ws.free("SAFETY", ["the caller's words"])
            if not order:
                return await self.ws.free("ASK.order")
        if not order:
            self.held = b""
            return await self.not_found()
        await self.open(order)
        if only_name(text, order) or self.c.case["stage"] in ("consent", "read_back"):
            self.held = b""
            return await self.carry_on()
        await super().run(**(dict(pcm=pcm, heard=(text, by)) if pcm is not None else dict(text=text)))

    async def not_found(self):
        if not self.customer:  # nothing about any order, not even whether it exists
            return await self.hang_up("CLOSE.unknown_caller")
        self.lost += 1
        if self.lost < TRIES:
            return await self.ws.free("ASK.order")
        await self.hang_up("CLOSE.no_order")

    async def hang_up(self, phrase):
        await self.ws.free(phrase)
        await self.ws.said_all()
        await self.ws.close()

    async def about(self, text):
        found = named(text, self.orders())
        if len(found) == 1 and found[0]["id"] != self.c.order["id"] and self.c.case["stage"] not in ("consent", "read_back"):
            await self.open(found[0])

    async def key(self, d):
        if self.c is None:
            self.keys = (self.keys + d)[-3:] if d.isdigit() else ""
            if len(self.keys) == 3:
                order, self.keys = by_digits(self.keys, self.orders()), ""
                await self.ws.hush()
                self.ws.skip = False
                self.later(self.not_found() if not order else self.by_key(order))
            return
        if self.c.case["stage"] not in ("consent", "read_back") or not d.isdigit():
            return
        self.interrupted()
        await self.ws.hush()
        self.ws.skip = False
        self.later(self.pressed(d))

    async def pressed(self, d):
        async with self.lock:
            await A.deliver(self.id, A.act(self.c, "[key pressed]", lambda: self.c.key(d)))

    def later(self, job):
        """Beside the listening loop, so the caller is still heard while the answer is being made."""
        t = asyncio.create_task(self.guard(job))
        self.jobs.add(t)
        t.add_done_callback(self.jobs.discard)

    async def by_key(self, order):
        await self.open(order)
        await self.carry_on()

    async def limit(self):
        await super().limit()
        await self.ws.said_all()
        await self.ws.close()

    def patience(self):
        """A caller who went to take a photo gets two minutes, not for ever: a phone line costs money."""
        return A.QUIET * (8 if self.c and self.c.case["stage"] in ("photo", "fixing") else 1)

    async def nobody_speaks(self, times):
        if self.c:
            return await super().nobody_speaks(times)
        await self.ws.free("ASK.order" if times < TRIES else "CLOSE.no_order")


async def answer(line, caller):
    """Runs one phone call from the first ring to the end."""
    if not A.voice["on"]:
        return await line.close()
    if A.PUBLIC:
        try:
            A.demo.open("")  # every caller gets a private demo shop
        except HTTPException:  # too many visitors right now
            return await line.close()
    line.call = call = PhoneCall(line, caller)
    player = asyncio.create_task(call.guard(line.play()))
    try:
        line.greeting = await line.free("GREET")
        await line.run()
    except (WebSocketDisconnect, RuntimeError, ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        line.closed = True
        player.cancel()
        call.stop()
        if A.demo.live.get(call.id) is line:
            del A.demo.live[call.id]
        await asyncio.to_thread(A.trace.flush)


def prepare():
    """The lines every call needs are spoken once at the start, so a caller does not wait for the first word."""
    if os.environ.get("SABOOT_PHONE_KEY") or os.environ.get("SABOOT_EXCHANGE"):
        for phrase in ("GREET", "ASK.order", "SAFETY", "CLOSE.unknown_caller"):
            A.voice["speaker"].say(render(phrase, evidence=["fixed line"], phone=True)[0])
        for o in A.demo.db.all("SELECT item, item_say FROM orders"):
            A.voice["speaker"].say(render("FACT.order", dict(item=(o["item_say"], o["item"])), ["fixed line"], phone=True)[0])


# ---- ways in ----------------------------------------------------------
def allowed(key):
    want = os.environ.get("SABOOT_PHONE_KEY", "")
    return len(want) >= 16 and secrets.compare_digest(want, key)


@routes.api_route("/phone/{key}", methods=["GET", "POST"])
async def where_to_connect(key: str, request: Request):
    """Phone companies may ask this address first. Exotel asks with GET and wants JSON, Twilio with POST and wants XML.
    Twilio tells the caller's number only here, so it is handed on to the connection."""
    if not allowed(key):
        raise HTTPException(404)
    url = f"wss://{request.headers.get('host', '')}/phone/{key}"
    if request.method == "GET":
        return dict(url=url)
    form = parse_qs((await request.body())[:20_000].decode("utf-8", "ignore"))
    number = callers.digits(form.get("From", [""])[0]) or ""
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><Response><Connect><Stream url="{url}"><Parameter name="from" value="{number}"/></Stream></Connect></Response>', media_type="text/xml")


@routes.websocket("/phone/{key}")
async def company(ws: WebSocket, key: str):
    if not allowed(key):
        return await ws.close(4403)
    await ws.accept()
    try:
        while True:
            m = json.loads(await ws.receive_text())
            if m.get("event") == "start":
                break
        line = Company(ws, m)
    except (WebSocketDisconnect, ValueError, KeyError, TypeError):
        return
    s = m["start"]
    await answer(line, str(s.get("from") or (s.get("customParameters") or {}).get("from") or ""))
    await line.end()


async def exchange():
    """Opens the port Asterisk connects to. Only this computer can reach it."""
    port = os.environ.get("SABOOT_EXCHANGE")
    if not port:
        return None

    async def ring(reader, writer):
        line = Exchange(reader, writer)
        await answer(line, "app")
        writer.close()
    return await asyncio.start_server(ring, "127.0.0.1", int(port))
