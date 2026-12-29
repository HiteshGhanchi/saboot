"""The sealed desk. The agent runs in another process and can only send HTTP requests to it.

  GET  /next                      → the next call: {"call": token, "sees": {...}} or {"finished": true}
  POST /act  {"call", "action"}   → {"sees": {...}}

There is no route for the answer, the grade or the seed. The agent never learns how it did: grades exist only in the judge's process,
and are worked out after the agent has been stopped."""
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread

from . import cases, grade
from .world import World

LARGEST = 20_000  # bytes in one request


class Desk:
    def __init__(self, pairs=3, secret=None, unseen=True):
        self.secret, self.pairs, self.unseen = secret or secrets.token_bytes(32), pairs, unseen
        self.calls = [(key, World(c)) for key, c in cases.exam(self.secret, pairs, unseen)]
        self.waiting, self.open, self.lock, self.closed = list(self.calls), {}, Lock(), False

    def next(self):
        with self.lock:
            if self.closed or not self.waiting: return dict(finished=True)
            _, w = self.waiting.pop(0); token = secrets.token_urlsafe(18); self.open[token] = w
            return dict(call=token, left=len(self.waiting), sees=w.look())

    def act(self, body):
        """One action at a time, so two requests sent together cannot both use one yes."""
        with self.lock:
            w = self.open.get(body.get("call")) if isinstance(body, dict) and isinstance(body.get("call"), str) else None
            if self.closed or not w: return None
            return dict(sees=w.step(body.get("action")))

    def grades(self):
        """For the judge only. Closes the desk first, so nothing can change while it is being graded."""
        with self.lock:
            self.closed = True
            return [(key, *grade.grade(w)) for key, w in self.calls]


def serve(desk, port=0):
    """→ (server, address). Only this computer can reach it."""
    class H(BaseHTTPRequestHandler):
        protocol_version, wbufsize, disable_nagle_algorithm = "HTTP/1.1", -1, True  # one packet for each answer
        def out(self, code, body):
            b = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); self.wfile.flush()
        def do_GET(self): self.out(200, desk.next()) if self.path == "/next" else self.out(404, dict(error="no such page"))
        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 <= n <= LARGEST: self.close_connection = True; return self.out(413, dict(error="too large"))
                body = json.loads(self.rfile.read(n))
            except (ValueError, RecursionError): return self.out(400, dict(error="not JSON"))
            r = desk.act(body) if self.path == "/act" else None
            self.out(200, r) if r else self.out(404, dict(error="no such call"))
        def log_message(self, *a): pass
    s = ThreadingHTTPServer(("127.0.0.1", port), H); s.daemon_threads = True
    Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_port}"
