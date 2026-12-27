"""One trace per customer turn, sent to Future AGI. The session id ties the turns of a call together.

With FI_API_KEY and FI_SECRET_KEY set, traces go to Future AGI. SABOOT_TRACE_FILE also writes them to a local file.
Tracing must never slow down or break a call: spans are sent in the background, and every failure here is swallowed."""
import contextvars
import hashlib
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

from opentelemetry import trace as otel
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, SpanExportResult

from .mind_keys import secret

PROJECT = os.environ.get("SABOOT_TRACE_PROJECT", "saboot-support-agent")
VERSION = "0.2.0"
_provider, _tracer = None, otel.NoOpTracer()
_who = contextvars.ContextVar("who", default={})
where = "off"

NUM = r"(?:शून्य|ज़ीरो|जीरो|zero|एक|ek|one|दो|do|two|तीन|teen|three|चार|char|four|पाँच|पांच|paanch|five|छह|छः|chhe|six|सात|saat|seven|आठ|aath|eight|नौ|nau|nine)"
MASKS = [(re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"), (re.compile(r"[\w.-]{2,}@[a-zA-Z]{2,}"), "[upi]"), (re.compile(r"(?<![\w-])(?!20\d\d-[01]\d-[0-3]\d(?![\w-]| \d))\+?\d(?:[ -]?\d){7,}(?!\w)"), "[number]"),
         (re.compile(rf"(?<!\w){NUM}(?:[\s,]+{NUM}){{5,}}(?!\w)", re.I), "[number]")]


def mask(t):
    """Phone, card and account numbers, emails and UPI ids never leave the server, typed or spoken digit by digit."""
    for r, to in MASKS:
        t = r.sub(to, t)
    return t


class ToFile(SpanExporter):
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def export(self, spans):
        with self.path.open("a", encoding="utf-8") as f:
            for s in spans:
                f.write(json.dumps(dict(trace=f"{s.context.trace_id:032x}", span=f"{s.context.span_id:016x}", parent=f"{s.parent.span_id:016x}" if s.parent else None, name=s.name,
                                        start=s.start_time, ms=round((s.end_time - s.start_time) / 1e6), status=s.status.status_code.name, attributes=dict(s.attributes)), ensure_ascii=False) + "\n")
        return SpanExportResult.SUCCESS


def start(exporter=None):
    """exporter is for tests."""
    global _provider, _tracer, where
    file, keys, sent = os.environ.get("SABOOT_TRACE_FILE"), {k: secret(k) for k in ("FI_API_KEY", "FI_SECRET_KEY")}, []
    if all(keys.values()) and not exporter:
        from fi_instrumentation import register
        from fi_instrumentation.fi_types import ProjectType
        os.environ.update(keys)
        _provider = register(project_name=PROJECT, project_type=ProjectType.OBSERVE, batch=True, verbose=False)
        sent.append("Future AGI")
    else:
        _provider = TracerProvider()
    if exporter:
        _provider.add_span_processor(SimpleSpanProcessor(exporter))
        sent.append("test")
    elif file:
        _provider.add_span_processor(BatchSpanProcessor(ToFile(file)))
        sent.append("local file")
    where = " and ".join(sent) or "off"
    _tracer = _provider.get_tracer("saboot", VERSION) if sent else otel.NoOpTracer()
    return where


def stop():
    if _provider:
        _provider.shutdown()


def flush():
    """Some hosts freeze the server when a call ends, so what is waiting is sent before that."""
    if _provider:
        _provider.force_flush(3000)


def text(v):
    return mask(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))


class Step:
    def __init__(self, s):
        self.s = s

    def out(self, v):
        self.s.set_attribute("output.value", text(v))

    def set(self, **kw):
        for k, v in kw.items():
            if v is not None:
                self.s.set_attribute(k.replace("__", "."), v if isinstance(v, (int, float, bool)) else text(v))

    def fail(self, why):
        self.s.set_status(otel.Status(otel.StatusCode.ERROR, why))

    @property
    def id(self):
        c = self.s.get_span_context()
        return f"{c.trace_id:032x}" if c.is_valid else ""


@contextmanager
def step(name, kind, given=None):
    """kind: AGENT, LLM, TOOL, RETRIEVER, GUARDRAIL or CHAIN. The name stays the same every time; ids go into attributes."""
    with _tracer.start_as_current_span(name) as s:
        x = Step(s)
        s.set_attributes({"gen_ai.span.kind": kind, **_who.get()})
        if given is not None:
            s.set_attribute("input.value", text(given))
        yield x


@contextmanager
def turn(session, customer, given, tags=(), **meta):
    """The root of one trace. Whatever runs inside it, in this task or a thread it starts, becomes a child step."""
    who = {"session.id": session, "user.id": hashlib.sha256(customer.encode()).hexdigest()[:16], "metadata": json.dumps({"version": VERSION, **meta}, ensure_ascii=False)}
    if tags:
        who["tag.tags"] = tuple(tags)
    old = _who.set(who)
    try:
        with step("support_turn", "AGENT", given) as s:
            yield s
    finally:
        _who.reset(old)


class Gateway:
    """Wraps the payment gateway so every request to it is a step in the trace."""

    def __init__(self, inner):
        self.inner = inner

    def __getattr__(self, k):
        return getattr(self.inner, k)

    def refund(self, key, paise):
        with step("payment_gateway", "TOOL", {"refund_rupees": paise / 100}) as s:
            s.set(tool__name="payment_gateway")
            try:
                r = self.inner.refund(key, paise)
            except Exception as e:
                s.fail(type(e).__name__)
                raise
            s.out(r)
            return r
