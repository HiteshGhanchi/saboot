"""The web server: the customer's order page, the call, and the human console. The payment gateway and courier are simulators.

Run: python -m saboot            (voice)
     SABOOT_VOICE=0 python -m saboot   (text only, no GPU needed)"""
import asyncio
import base64
import contextvars
import json
import os
import secrets
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..agent import judge, photo as photos, trace
from ..agent.mind import Mind
from ..core import hearing, policy
from ..core.controller import Controller
from ..core.db import DB
from ..core.evidence import records
from ..core.guides import Guides
from ..core.learn import Learned
from ..core.numbers import rupees
from ..core.switch import Switch
from ..sim.gateway import Gateway
from ..sim.seed import START, seed

HERE = Path(__file__).parent
DATA = Path(os.environ.get("SABOOT_DATA", HERE.parents[1] / "data"))
DATA.mkdir(parents=True, exist_ok=True)


class Demo:
    """Shop data, simulators and a clock that can be moved forward. Everything restarts clean with reset()."""

    def __init__(self, path=None):
        self.path, self.db, self.live = path, None, {}  # live: case id → websocket, so the console can reach an open page
        self.reset()

    def reset(self):
        self.shift, self.t0 = timedelta(0), time.time()
        if self.db:
            self.db.c.close()
        if self.path:
            for x in ("", "-wal", "-shm"):
                Path(str(self.path) + x).unlink(missing_ok=True)
        self.db, self.gw, self.photos = DB(str(self.path or ":memory:"), self.clock), trace.Gateway(Gateway()), {}
        self.run, self.turns, self.signed_in = secrets.token_hex(3), 0, {}  # signed_in: what the browser keeps → customer
        seed(self.db)

    def clock(self):
        return START + self.shift + timedelta(seconds=int(time.time() - self.t0))

    def case(self, id_):
        if not self.db.one("SELECT 1 FROM cases WHERE id=?", id_):
            raise HTTPException(404, "no such case")
        return Controller(self.db, self.gw, case_id=id_)


class Shops:
    """On a public link every visitor gets a private demo shop, kept in memory and dropped when idle or when there are too many.
    Without SABOOT_PUBLIC there is one shop, as on a laptop."""
    KEEP, IDLE, TURNS = 200, 2 * 3600, 40

    def __init__(self, first):
        self.first, self.all, self.now = first, OrderedDict(), contextvars.ContextVar("shop", default=None)
        self.day, self.used = "", 0

    def open(self, key):
        """→ (shop key, whether it is new)"""
        now, new = time.time(), key not in self.all
        for k in [k for k, (_, t) in self.all.items() if now - t > self.IDLE and not self.all[k][0].live]:
            self.all.pop(k)[0].db.c.close()
        if new:
            if len(self.all) >= self.KEEP:
                k = next((k for k, (d, _) in self.all.items() if not d.live), None)
                if k is None:
                    raise HTTPException(503, "too many visitors right now")
                self.all.pop(k)[0].db.c.close()
            key = secrets.token_urlsafe(18)
            self.all[key] = [Demo(), now]
        self.all[key][1] = now
        self.all.move_to_end(key)
        self.now.set(self.all[key][0])
        return key, new

    def spend(self):
        """Every turn costs model and listening time, so a public link has a limit per visitor and per day."""
        if not PUBLIC:
            return True
        d, today = self.here, time.strftime("%Y-%m-%d")
        if today != self.day:
            self.day, self.used = today, 0
        if d.turns >= self.TURNS or self.used >= int(os.environ.get("SABOOT_DAILY_TURNS", 300)):
            return False
        d.turns += 1
        self.used += 1
        return True

    def every(self):
        return [self.first, *(d for d, _ in self.all.values())]

    @property
    def here(self):
        """The visitor's shop itself. Needed for changing a value on it; reading works through demo directly."""
        return self.now.get() or self.first

    def __getattr__(self, name):
        return getattr(self.here, name)


QUIET = float(os.environ.get("SABOOT_QUIET", 15))  # seconds of silence before asking
PUBLIC = os.environ.get("SABOOT_PUBLIC") == "1"
demo = Shops(Demo(None if PUBLIC or os.environ.get("SABOOT_TEST") == "1" else DATA / "demo.db"))
mind = Mind()
voice = {"on": False, "why": "voice is switched off"}


def load_voice():
    from ..agent.voice import Ears, Speaker, TurnEnd
    voice.update(why="loading")
    voice["speaker"], voice["judge"], voice["ears"] = Speaker(), TurnEnd(), Ears()
    for _ in range(120):
        if voice["ears"].ready():
            for _ in range(0 if voice["ears"].cloud else 3):  # the first requests are slow, so they happen before any customer calls
                try:
                    voice["ears"].maya(b"\0" * 32000, timeout=60)
                except Exception:
                    pass
            phone.prepare()
            voice.update(on=True, why="")
            return
        time.sleep(1)
    voice.update(why="the listening model did not start")


@asynccontextmanager
async def life(app):
    if os.environ.get("SABOOT_VOICE", "1") != "0":
        async def go():
            try:
                await asyncio.to_thread(load_voice)
            except Exception as e:
                voice.update(why=f"voice could not start: {type(e).__name__}")
        app.state.loading = asyncio.create_task(go())
    trace.start()
    line = await phone.exchange()
    yield
    if line:
        line.close()
    trace.stop()
    if voice.get("ears"):
        voice["ears"].close()


app = FastAPI(title="Saboot", lifespan=life)


class OwnShop:
    """Finds the visitor's shop from a cookie before any page, API call or websocket runs."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if not PUBLIC or scope["type"] not in ("http", "websocket") or scope["path"] == "/health" or scope["path"].startswith(("/phone/", "/alerts/", "/v1/")):
            return await self.app(scope, receive, send)
        head = {k.decode().lower(): v.decode("latin1") for k, v in scope["headers"]}
        key = next((p.split("=", 1)[1] for p in head.get("cookie", "").split("; ") if p.startswith("shop=")), "")
        if scope["type"] == "websocket" and key not in demo.all:
            await receive()
            return await send({"type": "websocket.close", "code": 4403})
        try:
            key, new = demo.open(key)
        except HTTPException as e:
            return await Response(e.detail, e.status_code)(scope, receive, send)

        async def reply(m):
            if new and m["type"] == "http.response.start":
                safe = "; Secure" if head.get("x-forwarded-proto", scope["scheme"]) == "https" else ""
                m = {**m, "headers": [*m["headers"], (b"set-cookie", f"shop={key}; Path=/; HttpOnly; SameSite=Lax{safe}".encode())]}
            await send(m)
        await self.app(scope, receive, reply)


app.add_middleware(OwnShop)


# ---- customer ---------------------------------------------------------
def owned(case_id, token):
    c = demo.case(case_id)
    if not token or not secrets.compare_digest(str(c.case["data"].get("token", "")), token):
        raise HTTPException(403, "this case belongs to someone else")
    return c


def order_view(o):
    ev = demo.db.all("SELECT event,event_at FROM shipment_events WHERE order_id=? ORDER BY event_at", o["id"])
    t, p = policy.terms(o), demo.db.one("SELECT * FROM products WHERE item=?", o["item"]) or {}
    came = next((e["event_at"] for e in ev if e["event"] == "delivered"), None)
    until = policy.warranty_until({**o, **p}, came)
    return dict(id=o["id"], customer=o["customer_id"], category=t["label"] if t else "", item=o["item"], amount=rupees(o["paise"])[1], payment=o["payment"], placed_at=o["placed_at"], eta=o["eta"], status=o["status"], address=o["address"], events=ev, invoice=o["invoice"],
                model=p.get("model"), sku=p.get("sku"), warranty=until and until.isoformat())


class SignIn(BaseModel):
    customer: str


def me(request):
    """The signed-in customer, or None. The browser only holds a random key, so it cannot name an account it did not sign in to."""
    return demo.signed_in.get(request.cookies.get("account", ""))


@app.post("/api/signin")
def sign_in(b: SignIn, r: Response):
    """The demo signs in without a password, because its customers are made up. A real shop's own login takes this place."""
    if not demo.db.one("SELECT 1 FROM customers WHERE id=?", b.customer):
        raise HTTPException(404, "no such customer")
    key = secrets.token_urlsafe(24)
    demo.signed_in[key] = b.customer
    while len(demo.signed_in) > 500:
        demo.signed_in.pop(next(iter(demo.signed_in)))
    r.set_cookie("account", key, httponly=True, samesite="lax")
    return dict(ok=True)


@app.get("/api/orders")
def orders(request: Request):
    """Only the orders of the signed-in account."""
    who = me(request)
    calling = {demo.case(i).order["id"] for i, ws in demo.live.items() if isinstance(ws, phone.Line)}
    return dict(today=demo.db.today().isoformat(), me=who, customers=demo.db.all("SELECT id,name,city,since FROM customers ORDER BY id"),
                orders=[order_view(o) | dict(on_phone=o["id"] in calling) for o in demo.db.all("SELECT * FROM orders WHERE customer_id=? ORDER BY placed_at DESC, id DESC", who)])


@app.get("/api/status")
def status():
    from ..agent.mind import LABELS
    return dict(tracing=trace.where, voice=voice["on"], why=voice["why"], first_model=LABELS[mind.order[0]], backup_model=LABELS[mind.order[1]])


class Start(BaseModel):
    order_id: str


@app.post("/api/calls")
def start(b: Start, request: Request):
    if not demo.db.one("SELECT 1 FROM orders WHERE id=? AND customer_id=?", b.order_id, me(request)):
        raise HTTPException(404, "no such order on this account")
    old = demo.db.one("SELECT id FROM cases WHERE order_id=? AND stage!='closed' ORDER BY id DESC", b.order_id)
    c = Controller(demo.db, demo.gw, case_id=old["id"]) if old else Controller(demo.db, demo.gw, order_id=b.order_id)
    if not c.case["data"].get("token"):
        c.put(token=secrets.token_urlsafe(18))
    if not c.get("caller"):
        c.fact("caller", "signed in to the account", "order page", "recorded")
    return dict(case_id=c.id, token=c.case["data"]["token"])


def receipt(c):
    """The customer's copy. Internal reasons stay out of it."""
    db, d, a = demo.db, c.decision(), c.action()
    words = dict(reason="You told us", symptom="What goes wrong", fixed="After the step", photo="Photo", short_paid="Amount you said was short", danger="Safety problem", receipt="Delivery", money="Money", earlier_promise="Earlier promise you mentioned", address="Address")
    told = [dict(id=f["id"], label=words[f["kind"]], value=rupees(int(f["value"]))[1] if f["kind"] == "short_paid" else f["value"].replace("_", " "), strength=f["strength"], at=f["at"]) for f in db.all("SELECT * FROM facts WHERE case_id=? AND superseded_by IS NULL", c.id) if f["kind"] in words]
    checked = [dict(id=f["id"], label=f["kind"].replace("_", " "), value=rupees(int(f["value"]))[1] if f["kind"] == "paid" else f["value"], source=f["source"], strength=f["strength"]) for f in db.all("SELECT * FROM facts WHERE case_id=? AND superseded_by IS NULL", c.id) if f["kind"] in ("paid", "shipped", "out_for_delivery", "delivered")]
    what = dict(offer="You qualify", refuse="Not possible under the return rules. You can still ask for a person", person="A person will decide")
    owner = {"agent": "Saboot", "support team": "Support team", "support lead": "Support lead", "returns team": "Returns team", "service team": "Service team"}
    return dict(case=f"K-{c.id}", stage=c.case["stage"], told=told, checked=checked,
                checks=d["checks"] if d else [], decided=d and dict(result=what[d["outcome"]], rule=d["rule"] if d["outcome"] != "person" else "Sent for review", options=[o["kind"] for o in d["options"]]),
                action=a and dict(kind=a["kind"], amount=rupees(a["paise"])[1] if a["paise"] else "", state=a["state"], bank_ref=a["bank_ref"], gateway_ref=a["gateway_ref"]),
                tried=[dict(text=t["text"], source=t["source"], worked=bool(t["worked"])) for t in c.guides.of_case(c.id)],
                promises=[dict(id=p["id"], about=p["about"], due_on=p["due_on"], check_on=p["check_on"], state=p["state"], owner=owner.get(p["owner"], "Support team")) for p in db.all("SELECT * FROM promises WHERE case_id=?", c.id)],
                messages=db.all("SELECT id,promise_id,text,at FROM messages WHERE case_id=? ORDER BY id", c.id), buttons=bool(c.case["data"].get("buttons")), show=c.case["data"].get("show"), order=order_view(demo.db.one("SELECT * FROM orders WHERE id=?", c.order["id"])))


@app.get("/api/cases/{id_}")
def get_case(id_: int, x_case_token: str = Header("")):
    return receipt(owned(id_, x_case_token))


@app.post("/api/cases/{id_}/photo")
async def photo(id_: int, r: Request, x_case_token: str = Header(""), sample: str = ""):
    """sample: the demo page's two stand-ins. "ok" skips the check, which only makes sense while no real money moves. "ai" is checked like any photo."""
    c, b = owned(id_, x_case_token), bytearray()
    if c.case["stage"] != "photo":
        raise HTTPException(409, "no photo is needed right now")
    async for part in r.stream():
        b += part
        if len(b) > 6_000_000:
            raise HTTPException(413, "the photo is too large")
    b, code = photos.sample(sample == "ai") if sample in ("ok", "ai") else bytes(b), c.case["data"].get("photo_code")
    try:
        await asyncio.to_thread(photos.read, b)
    except photos.NotAPhoto:
        raise HTTPException(400, "a JPEG or PNG photo is needed") from None
    if sample != "ok":
        if not demo.spend():
            raise HTTPException(429, "the limit for today is reached")
        if photos.on:
            await deliver(id_, [c.say("WAIT.photo")])
    with trace.turn(session(c), c.order["customer"], "[photo added]", ["page"], **meta(c)) as s:
        with trace.step("decide", "CHAIN", {"stage": "photo", "customer": "[photo added]"}) as d:
            x = dict(doubts=[], notes=["the demo's sample photo, not checked"], code=code) if sample == "ok" else await asyncio.to_thread(check_photo, c, b, code, sample == "ai")
            lines = c.photo(x)  # nothing if the call moved on while the photo was being checked
            d.out([dict(phrase=u["phrase"], evidence=u["evidence"]) for u in lines])
        answered(s, c, lines, "photo")
    if not lines:
        raise HTTPException(409, "no photo is needed right now")
    demo.photos[id_] = b
    await deliver(id_, lines)
    return dict(ok=True)


def check_photo(c, b, code, drawn):
    got = c.get("delivered")
    others = [p["print"] for p in demo.db.all("SELECT print FROM photos WHERE order_id!=? AND print IS NOT NULL", c.order["id"])]
    return photos.check(b, c.order["item"], c.case["data"].get("reason"), got and date.fromisoformat(got["value"][:10]), demo.clock(), others, code, drawn)


class Address(BaseModel):
    text: str


@app.post("/api/cases/{id_}/address")
def address(id_: int, b: Address, x_case_token: str = Header("")):
    if not owned(id_, x_case_token).address(b.text):
        raise HTTPException(409, "the address can no longer be changed here")
    return dict(ok=True)


class Arrived(BaseModel):
    promise_id: int
    arrived: bool


@app.post("/api/cases/{id_}/confirm")
def confirm(id_: int, b: Arrived, x_case_token: str = Header("")):
    c = owned(id_, x_case_token)
    p = demo.db.one("SELECT * FROM promises WHERE id=? AND case_id=? AND state='asked'", b.promise_id, id_)
    if not p or not c.promises.answer(p["id"], b.arrived, c.refunds):
        raise HTTPException(409, "nothing to confirm right now")
    return dict(ok=True)


@app.post("/api/cases/{id_}/facts/{fact}/dispute")
def dispute(id_: int, fact: int, x_case_token: str = Header("")):
    c = owned(id_, x_case_token)
    if not demo.db.one("SELECT 1 FROM facts WHERE id=? AND case_id=?", fact, id_):
        raise HTTPException(404, "no such line")
    demo.db.set("facts", fact, strength="contested")
    if c.case["stage"] not in ("sent", "closed"):
        c.person("customer disputes a recorded fact", [f"F{fact}"])
    else:
        c.promises.person(id_, "customer disputes a recorded fact")
    return dict(ok=True)


# ---- the call ---------------------------------------------------------
def aloud(ws):
    """Simulated callers read, so no voice is made for them."""
    return voice["on"] and not getattr(ws, "silent", False)


async def deliver(case_id, lines):
    """Text goes first, sound follows line by line, so the customer never waits for the whole answer."""
    ws = demo.live.get(case_id)
    if not ws:
        return
    if any(u["phrase"] == "CHECKING" for u in lines):  # the page shows each check while the line about checking is spoken
        await ws.send_json(dict(type="checks", checks=demo.case(case_id).decision()["checks"]))
    for n, u in enumerate(lines):
        audio = None
        if aloud(ws):
            try:
                audio = base64.b64encode(await asyncio.to_thread(voice["speaker"].say, u["say"])).decode()
            except Exception:
                audio = None  # the page still shows the text
        ws.state.playing.add(u["id"])
        await ws.send_json(dict(type="say", id=u["id"], text=u["show"], act=u["act"], evidence=u["evidence"], audio=audio, last=n == len(lines) - 1))
    c = demo.case(case_id)
    await ws.send_json(dict(type="receipt", receipt=receipt(c)))
    if aloud(ws):
        app.state.warm = asyncio.create_task(asyncio.to_thread(prepare, c.likely()))


preparing = threading.Lock()


def prepare(lines):
    """One at a time, so preparing never takes the processor away from a customer who is waiting."""
    if preparing.acquire(blocking=False):
        try:
            for t in lines:
                voice["speaker"].say(t)
        finally:
            preparing.release()


def meta(c):
    return dict(order=c.order["id"], case=c.id, stage=c.case["stage"])


def session(c):
    return f"{demo.run}-K{c.id}"


def look(given, check):
    """The policy check as its own step in the trace: what was compared, and what came out."""
    with trace.step("check_policy", "TOOL", given) as s:
        x = check()
        s.set(tool__name="check_policy", saboot__outcome=x["outcome"], saboot__rule=x["rule"])
        s.out({c["what"]: c["value"] for c in x["checks"]})
        return x


Controller.look = staticmethod(look)


def answered(s, c, lines, stage):
    """Puts the reply on the trace together with the records it rests on, which is what evals check it against."""
    proof = records(demo.db, c.order, lines)
    with trace.step("read_evidence", "RETRIEVER", [u["phrase"] for u in lines]) as r:
        r.out(proof)
    s.out("\n".join(u["show"] for u in lines))
    s.set(saboot__evidence="\n".join(proof), saboot__phrases=", ".join(u["phrase"] for u in lines), saboot__stage_before=stage, saboot__stage_after=c.case["stage"], saboot__handed_over=c.case["stage"] == "person")


def act(c, what, do):
    """A button or a photo is a turn too: it can move money, so it gets the same trace."""
    stage = c.case["stage"]
    with trace.turn(session(c), c.order["customer"], what, ["page"], **meta(c)) as s:
        with trace.step("decide", "CHAIN", {"stage": stage, "customer": what}) as d:
            lines = do()
            d.out([dict(phrase=u["phrase"], evidence=u["evidence"]) for u in lines])
        answered(s, c, lines, stage)
    return lines


class Session:
    tags = ()

    def __init__(self, ws, case_id):
        self.ws, self.id, self.c = ws, case_id, demo.case(case_id)
        self.lock, self.work, self.held, self.seg, self.buf, self.watching = asyncio.Lock(), None, b"", None, b"", None

    async def sound(self, pcm):
        """16 kHz sound from the customer, in pieces of any size."""
        if self.seg is None:
            from ..agent.voice import Segmenter
            self.seg = Segmenter(voice["judge"].finished)
            self.watching = asyncio.create_task(self.guard(self.watch()))
        self.buf += pcm
        while len(self.buf) >= 1024:
            frame, self.buf = self.buf[:1024], self.buf[1024:]
            r = self.seg.feed(frame)
            if r:
                self.ws.state.talking, self.ws.state.since, self.ws.state.asked = r == "speech", time.monotonic(), 0
            if r == "speech":
                self.ws.state.playing.clear()
                self.interrupted()
                await self.ws.send_json(dict(type="stop"))
            elif r:
                self.held += r
                self.begin(pcm=self.held)

    def stop(self):
        for t in (self.work, self.watching):
            if t:
                t.cancel()

    async def about(self, text):
        """The phone line uses this to notice that the caller has moved on to another order."""

    async def run(self, text=None, pcm=None, heard=None):
        """Until the controller is called nothing has happened, so a customer who keeps talking can simply cancel this."""
        spoken, t0 = pcm is not None, time.perf_counter()
        text = hearing.hide(text) if text else text  # before the trace, the model or the database see it
        with trace.turn(session(self.c), self.c.order["customer"], "[speech]" if spoken else text, ["voice" if spoken else "typed", *self.tags], **meta(self.c)) as s:
            try:
                lines = await self.answer(s, text, pcm, t0, heard)
            except asyncio.CancelledError:
                s.set(saboot__interrupted=True)
                raise
        if lines:
            await deliver(self.id, lines)

    async def answer(self, s, text, pcm, t0, heard=None):
        ms, second, heard_by = {}, text, "typed"
        if pcm is not None:
            with trace.step("listen", "CHAIN", f"[{len(pcm) / 32000:.1f} s of audio]") as x:
                text, heard_by = heard or await voice["ears"].hear(pcm)
                missed = text is None
                text = hearing.hide(hearing.tidy(text or ""))
                x.set(saboot__listener=heard_by)
                x.out(text)
            s.set(input__value=text)
            ms["listen"] = round((time.perf_counter() - t0) * 1000)
            if not text and missed:  # they did speak, but no listener answered in time. Silence would feel like a dead line
                self.held, self.work = b"", None
                return act(self.c, "[not heard]", lambda: [self.c.say("REPEAT")])
            if not text:
                self.held = b""
                return []
            second = None
            await self.about(text)
        await self.ws.send_json(dict(type="heard", text=text))
        check = pcm is not None and hearing.one_word(text) and self.c.case["stage"] in ("consent", "read_back")
        t = time.perf_counter()
        topics = self.c.topics()
        jobs = [asyncio.to_thread(mind.ask, self.c.last_line(), text, *([topics] if topics else []))]
        if check:
            jobs.append(asyncio.to_thread(self.check, pcm, text))
        (move, model, ms["think"], skipped), *more = await asyncio.gather(*jobs)
        if more:
            second = more[0]
        ms["think_and_check"] = round((time.perf_counter() - t) * 1000)
        self.held, self.work = b"", None  # from here on it counts
        async with self.lock:
            stage = self.c.case["stage"]
            with trace.step("decide", "CHAIN", {"stage": stage, "form": move, "second_listener": second if check else None}) as d:
                lines = self.c.turn(text, move, second, model, ms, s.id)
                d.out([dict(phrase=u["phrase"], evidence=u["evidence"]) for u in lines])
            answered(s, self.c, lines, stage)
            t = time.perf_counter()
            if aloud(self.ws):
                with trace.step("speak", "TOOL", lines[0]["show"]):
                    await asyncio.to_thread(voice["speaker"].say, lines[0]["say"])
            ms["speak"] = round((time.perf_counter() - t) * 1000)
            ms["total"] = round((time.perf_counter() - t0) * 1000)
            s.set(**{f"saboot__ms_{k}": v for k, v in ms.items()}, saboot__model=model)
            await self.ws.send_json(dict(type="behind", move=move, model=model, skipped=skipped, ms=ms, second=second if check else None, heard_by=heard_by, trace=s.id))
        return lines

    def check(self, pcm, text):
        with trace.step("second_listener", "GUARDRAIL", text) as x:
            r = voice["ears"].check(pcm)
            r = hearing.hide(r) if r else r
            x.out("could not be reached" if r is None else r)
            return r

    async def limit(self):
        await self.ws.send_json(dict(type="limit", text="This demo has reached its limit for now. Please try again tomorrow."))

    def begin(self, **kw):
        if not demo.spend():
            self.held = b""
            self.work = asyncio.create_task(self.guard(self.limit()))
            return
        self.work = asyncio.create_task(self.guard(self.run(**kw)))

    async def guard(self, job):
        try:
            await job
        except (WebSocketDisconnect, RuntimeError):
            pass

    async def watch(self):
        """On a voice call, asks twice when nobody speaks, then ends the call. The case stays open.
        Never while a line is playing, a reply is being made, or the customer is off taking a photo."""
        q = self.ws.state
        while True:
            await asyncio.sleep(QUIET / 15)
            if q.playing or q.talking or self.work and not self.work.done():
                q.since = time.monotonic() if not q.playing else q.since
                continue
            if time.monotonic() - q.since < self.patience():
                continue
            q.asked += 1
            async with self.lock:
                await self.nobody_speaks(q.asked)
            q.since = time.monotonic()
            if q.asked > 2:
                for _ in range(40):  # let the goodbye play
                    if not q.playing:
                        break
                    await asyncio.sleep(.25)
                await self.ws.close(4000)
                return

    def patience(self):
        return float("inf") if self.c.case["stage"] == "photo" else QUIET * (8 if self.c.case["stage"] == "fixing" else 1)

    async def nobody_speaks(self, times):
        await deliver(self.id, act(self.c, "[silence]", lambda: self.c.silent(times)))

    def interrupted(self):
        """The customer spoke again before we answered: join the two pieces into one turn."""
        if self.work and not self.work.done():
            self.work.cancel()
            return True
        self.held = b""
        return False


@app.websocket("/ws/{id_}")
async def call(ws: WebSocket, id_: int, token: str = ""):
    try:
        owned(id_, token)
    except HTTPException:
        await ws.close(4403)
        return
    await ws.accept()
    ws.state.playing, ws.state.since, ws.state.talking, ws.state.asked = set(), time.monotonic(), False, 0
    if id_ in demo.live:
        await demo.live[id_].close(4409)
    demo.live[id_] = ws
    s = Session(ws, id_)
    if s.c.phone:
        s.c.put(channel="page")
    try:
        s.c.refunds.reconcile()
        await deliver(id_, s.c.greet())
        while True:
            m = await ws.receive()
            if m["type"] == "websocket.disconnect":
                break
            if m.get("bytes") is not None:
                if not voice["on"] or len(m["bytes"]) > 64_000:
                    continue
                await s.sound(m["bytes"])
                continue
            try:
                j = json.loads(m.get("text") or "{}")
            except ValueError:
                continue
            if not isinstance(j, dict):
                continue
            if j.get("type") == "played" and isinstance(j.get("id"), int):
                s.c.heard(j["id"])
                ws.state.playing.discard(j["id"])
                ws.state.since = time.monotonic()
            elif j.get("type") == "text" and str(j.get("text", "")).strip():
                ws.state.since, ws.state.asked = time.monotonic(), 0
                if not (s.work and not s.work.done()):
                    s.begin(text=str(j["text"]).strip()[:500])
            elif j.get("type") == "tap":
                async with s.lock:
                    yes = j.get("yes") is True
                    await deliver(id_, act(s.c, "[tapped yes]" if yes else "[tapped no]", lambda: s.c.tap(yes)))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        s.stop()
        if demo.live.get(id_) is ws:
            del demo.live[id_]
        await asyncio.to_thread(trace.flush)


# ---- human console ----------------------------------------------------
def staff(request: Request, key):
    if PUBLIC:
        return  # each visitor only ever sees their own pretend shop
    want = os.environ.get("SABOOT_CONSOLE_KEY")
    if want:
        if not secrets.compare_digest(want, key):
            raise HTTPException(403, "console key needed")
    elif request.client.host not in ("127.0.0.1", "::1", "testclient") or {"x-forwarded-for", "cf-connecting-ip"} & set(request.headers):  # a tunnel looks local too
        raise HTTPException(403, "set SABOOT_CONSOLE_KEY to open the console from another computer")


@app.get("/api/console")
def queue(request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    rows = demo.db.all("SELECT c.id,c.stage,c.owner,c.opened_at,o.id order_id,o.item FROM cases c JOIN orders o ON o.id=c.order_id ORDER BY c.stage='person' DESC, c.id DESC")
    return dict(now=demo.db.now(), gateway=demo.gw.mode, cases=rows, numbers=numbers(), stopped=Switch(demo.db).stopped())


def numbers():
    """How the shop's calls went. A call counts once the customer has said or done something."""
    db = demo.db
    calls = {r["id"] for r in db.all("SELECT DISTINCT c.id FROM cases c JOIN turns t ON t.case_id=c.id")}
    passed = {r["case_id"]: r["basis"] for r in db.all("SELECT case_id,basis FROM promises WHERE about='person' ORDER BY id DESC") if not r["basis"].startswith("confirm the replacement")}
    why = {}
    for i in calls & set(passed):
        why[passed[i]] = why.get(passed[i], 0) + 1
    one = lambda q: db.one(q)["n"]
    return dict(gaps=one("SELECT COUNT(DISTINCT question) n FROM gaps WHERE state='open'"), learned=one("SELECT COUNT(*) n FROM answers WHERE state='approved'"), helped=one("SELECT COALESCE(SUM(used-failed),0) n FROM answers"),
                calls=len(calls), alone=len(calls - set(passed)), why=sorted(why.items(), key=lambda x: -x[1]),
                refunds=one("SELECT COUNT(*) n FROM actions WHERE kind='refund' AND state NOT IN ('failed')"), consents=one("SELECT COUNT(*) n FROM consents"), actions=one("SELECT COUNT(*) n FROM actions"),
                promises={r["state"]: r["n"] for r in db.all("SELECT state,COUNT(*) n FROM promises GROUP BY state")})


@app.get("/api/console/{id_}")
def detail(id_: int, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    c, db = demo.case(id_), demo.db
    d, a = c.decision(), c.action()
    f = {x["kind"]: x["value"] for x in db.all("SELECT * FROM facts WHERE case_id=? AND superseded_by IS NULL", id_)}
    last = db.one("SELECT text FROM turns WHERE case_id=? ORDER BY id DESC", id_)
    facts = [{**x, "value": rupees(int(x["value"]))[1]} if x["kind"] in ("paid", "short_paid") else x for x in db.all("SELECT * FROM facts WHERE case_id=? ORDER BY id", id_)]
    brief = [f"{c.order['item'].capitalize()}, {rupees(c.order['paise'])[1]}, paid by {c.order['payment']}.",
             f"Customer says: {f['reason'].replace('_', ' ')}." if "reason" in f else f"Customer's last words: “{last['text']}”" if last else "The customer has not said anything yet.",
             *([f"Photo: {f['photo_check']}."] if "photo_check" in f else []),
             *(f"{'Worked' if t['worked'] else 'Did not work'}: {t['text']} ({t['source']})" for t in c.guides.of_case(id_)),
             f"{a['kind'].capitalize()} is {a['state']}." if a else (f"Rule: {d['rule']}." if d else "Nothing has been decided.")]
    return dict(brief=brief, case=dict(id=id_, stage=c.case["stage"], owner=c.case["owner"], order=c.order["id"], live=id_ in demo.live), facts=facts, decision=d, action=a,
                promises=db.all("SELECT * FROM promises WHERE case_id=?", id_), turns=[{**t, "move": json.loads(t["move"]), "ms": json.loads(t["ms"])} for t in db.all("SELECT * FROM turns WHERE case_id=? ORDER BY id", id_)],
                said=db.all("SELECT id,phrase,show,evidence,heard,at FROM utterances WHERE case_id=? ORDER BY id", id_), messages=db.all("SELECT * FROM messages WHERE case_id=?", id_), photo=id_ in demo.photos)


@app.get("/api/console/{id_}/photo")
def see_photo(id_: int, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    if id_ not in demo.photos:
        raise HTTPException(404)
    b = demo.photos[id_]
    return Response(b, media_type="image/png" if b[:4] == b"\x89PNG" else "image/jpeg")


class Flip(BaseModel):
    stop: bool
    name: str


@app.post("/api/switch")
def switch(b: Flip, request: Request, x_console_key: str = Header("")):
    """Stops all refunds, or starts them again. Both need a name."""
    staff(request, x_console_key)
    who = b.name.strip()[:60]
    if not who:
        raise HTTPException(400, "a name is needed")
    Switch(demo.db).stop("stopped by hand", who) if b.stop else Switch(demo.db).start(who)
    return dict(ok=True, stopped=Switch(demo.db).stopped())


class Reply(BaseModel):
    name: str
    text: str = ""
    done: bool = False


@app.post("/api/console/{id_}/reply")
async def reply(id_: int, b: Reply, request: Request, x_console_key: str = Header("")):
    """A named person takes the case, writes to the customer, or finishes it."""
    staff(request, x_console_key)
    if not b.name.strip():
        raise HTTPException(400, "a name is needed")
    c = demo.case(id_)
    demo.db.set("cases", id_, owner=b.name.strip()[:60], stage="closed" if b.done else "person")
    if b.text.strip():
        demo.db.add("messages", case_id=id_, text=f"{b.name.strip()[:60]}: {b.text.strip()[:1000]}", at=demo.db.now())
    if b.done or b.text.strip():
        demo.db.c.execute("UPDATE promises SET state='kept' WHERE case_id=? AND about='person' AND state IN ('open','missed')", (id_,))
    if id_ in demo.live:
        await demo.live[id_].send_json(dict(type="receipt", receipt=receipt(c)))
    return dict(ok=True)


# ---- getting better: the team answers what Saboot could not -------------
class Answer(BaseModel):
    category: str = "all"
    question: str
    answer: str
    source: str
    name: str
    gap: int | None = None


class Who(BaseModel):
    name: str


def an_answer(id_):
    a = demo.db.one("SELECT * FROM answers WHERE id=?", id_)
    if not a:
        raise HTTPException(404, "no such answer")
    return a


@app.get("/api/learn")
def learned(request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    gaps = demo.db.all("SELECT g.id,g.question,g.case_id,o.item,o.category FROM gaps g JOIN cases c ON c.id=g.case_id JOIN orders o ON o.id=c.order_id WHERE g.state='open' ORDER BY g.id DESC")
    return dict(gaps=gaps, guides=Guides(demo.db).report(), answers=demo.db.all("SELECT * FROM answers ORDER BY id DESC"), categories={"all": "All products"} | {k: v["label"] for k, v in policy.VERSIONS[max(policy.VERSIONS)].items() if isinstance(v, dict)})


@app.post("/api/learn")
def write_answer(b: Answer, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    if not b.name.strip():
        raise HTTPException(400, "a name is needed")
    id_, wrong = Learned(demo.db).draft(b.category, b.question[:300], b.answer[:400], b.source[:1500], b.name.strip()[:60], b.gap)
    return dict(id=id_, problems=wrong)


checks_today = {"day": "", "used": 0}  # every check uses a Future AGI credit


@app.post("/api/learn/{id_}/check")
async def check_answer(id_: int, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    a, today, shop = an_answer(id_), time.strftime("%Y-%m-%d"), demo.here
    if checks_today["day"] != today:
        checks_today.update(day=today, used=0)
    if checks_today["used"] >= int(os.environ.get("SABOOT_DAILY_CHECKS", 5 if PUBLIC else 50)):
        raise HTTPException(429, "no more checks today")
    checks_today["used"] += 1
    ok, why = await asyncio.to_thread(judge.supported, a["question"], a["text"], a["source"])
    Learned(shop.db).checked(id_, ok, why, f"Future AGI, {judge.EVAL}")
    return dict(passed=ok, reason=why)


@app.post("/api/learn/{id_}/approve")
def approve_answer(id_: int, b: Who, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    an_answer(id_)
    if not Learned(demo.db).approve(id_, b.name[:60]):
        raise HTTPException(409, "it must pass the Future AGI check first, and needs a name")
    return dict(ok=True)


@app.post("/api/learn/{id_}/pause")
def pause_answer(id_: int, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    an_answer(id_)
    demo.db.set("answers", id_, state="paused", eval_passed=None)
    return dict(ok=True)


# ---- demo controls, clearly labelled as a simulation -------------------
class Control(BaseModel):
    do: str
    value: str = ""


@app.post("/api/demo")
def control(b: Control, request: Request, x_console_key: str = Header("")):
    staff(request, x_console_key)
    if b.do == "reset":
        demo.reset()
    elif b.do == "day":
        from ..core.refunds import Promises
        for _ in range(max(1, min(int(b.value or 1), 30))):
            demo.here.shift += timedelta(1)
            Promises(demo.db).tick()
    elif b.do == "gateway" and b.value in ("ok", "timeout_after", "timeout_before", "down"):
        demo.gw.inner.mode = b.value
    elif b.do == "alert":  # what a real alert does, but only in this visitor's shop
        futureagi.stop([demo.here], futureagi.EXAMPLE)
    elif b.do == "retry":
        from ..core.refunds import Refunds
        Refunds(demo.db, demo.gw).reconcile()
        for a in demo.db.all("SELECT * FROM actions WHERE kind='refund' AND state='pending'"):
            Controller(demo.db, demo.gw, case_id=a["case_id"]).promises.refund(a)
    elif b.do == "event" and b.value in ("processed", "referenced", "failed"):
        from ..core.refunds import Refunds
        a = demo.db.one("SELECT * FROM actions WHERE kind='refund' AND state NOT IN ('confirmed','failed') ORDER BY id DESC")
        if not a:
            raise HTTPException(409, "there is no refund to update")
        return dict(result=Refunds(demo.db, demo.gw).event(demo.gw.make_event(a["idempotency_key"], b.value, f"RFND{5520 + a['id']}" if b.value == "referenced" else None)))
    else:
        raise HTTPException(400, "unknown control")
    return dict(ok=True, now=demo.db.now())


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/")
def landing():
    return FileResponse(HERE / "landing.html")


@app.get("/shop")
def page():
    return FileResponse(HERE / "customer.html")


@app.get("/console")
def console():
    return FileResponse(HERE / "console.html")


@app.get("/health")
def health():
    return dict(ok=True)


from . import futureagi, phone  # noqa: E402  they need everything above

app.include_router(phone.routes)
app.include_router(futureagi.routes)
