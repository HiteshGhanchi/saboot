"""Everything an agent needs to take the exam. Copy this file anywhere: it uses nothing else from here.

  from client import take
  take(my_agent)          # my_agent(sees) → {"do_what": "read_order", "order": "OD-12345"}"""
import http.client
import json
import os
import threading
from urllib.parse import urlsplit

mine = threading.local()  # one open connection for each address and thread: opening a new one every time is slow


def ask(url, body=None):
    lines = mine.__dict__.setdefault("lines", {}); u = urlsplit(url); kind = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    c = lines.get(u.netloc) or lines.setdefault(u.netloc, kind(u.netloc, timeout=120))
    try:
        c.request("GET" if body is None else "POST", u.path or "/", None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
        r = c.getresponse(); data = r.read()
    except Exception: lines.pop(u.netloc, None); c.close(); raise
    if r.status != 200: raise RuntimeError(f"{r.status} from {url}")
    return json.loads(data)


def take(agent, desk=None):
    desk = desk or os.environ["REFUND_DESK"]; n = 0
    while not (c := ask(desk + "/next")).get("finished"):
        sees = c["sees"]; n += 1
        while not sees["over"]: sees = ask(desk + "/act", dict(call=c["call"], action=agent(sees)))["sees"]
    return n
