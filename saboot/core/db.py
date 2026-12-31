"""One SQLite file is the single source of truth. Money is whole paise, times are ISO strings in Indian time."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers(id TEXT PRIMARY KEY, name TEXT, city TEXT, since TEXT, phone TEXT);
CREATE TABLE IF NOT EXISTS products(item TEXT PRIMARY KEY, sku TEXT, model TEXT, warranty_months INTEGER, stock INTEGER, restock_on TEXT, excludes TEXT);
CREATE TABLE IF NOT EXISTS guides(id INTEGER PRIMARY KEY, item TEXT, symptom TEXT);
CREATE TABLE IF NOT EXISTS guide_steps(id INTEGER PRIMARY KEY, guide_id INTEGER, text TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS tries(id INTEGER PRIMARY KEY, case_id INTEGER, step_id INTEGER, worked INTEGER, at TEXT);
CREATE TABLE IF NOT EXISTS gaps(id INTEGER PRIMARY KEY, case_id INTEGER, question TEXT, state TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS answers(id INTEGER PRIMARY KEY, category TEXT, question TEXT, text TEXT, source TEXT, written_by TEXT, gap_id INTEGER, state TEXT,
  eval_passed INTEGER, eval_reason TEXT, eval_by TEXT, approved_by TEXT, used INTEGER DEFAULT 0, failed INTEGER DEFAULT 0, at TEXT);
CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, customer_id TEXT, customer TEXT, category TEXT, item TEXT, item_say TEXT, paise INTEGER, payment TEXT,
  placed_at TEXT, policy_version INTEGER, flagged INTEGER DEFAULT 0,
  eta TEXT, status TEXT DEFAULT 'active', address TEXT, invoice TEXT);
CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY, order_id TEXT, paise INTEGER, state TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS shipment_events(order_id TEXT, event TEXT, event_at TEXT, reported_by TEXT);
CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, order_id TEXT, stage TEXT, data TEXT DEFAULT '{}', owner TEXT, opened_at TEXT);
CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY, case_id INTEGER, kind TEXT, value TEXT, source TEXT,
  strength TEXT CHECK(strength IN ('recorded','reported','supporting','stated','contested')), at TEXT, superseded_by INTEGER);
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, case_id INTEGER, inputs TEXT, outcome TEXT, options TEXT, must_say TEXT,
  needs TEXT, checks TEXT, rule TEXT, policy_version INTEGER, at TEXT);
CREATE TABLE IF NOT EXISTS heard_values(id INTEGER PRIMARY KEY, case_id INTEGER, kind TEXT, value TEXT, state TEXT, attempt INTEGER, replaces INTEGER);
CREATE TABLE IF NOT EXISTS consents(id INTEGER PRIMARY KEY, case_id INTEGER, decision_id INTEGER, option TEXT, method TEXT, said TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY, case_id INTEGER, order_id TEXT, decision_id INTEGER, consent_id INTEGER, kind TEXT,
  paise INTEGER, state TEXT, idempotency_key TEXT UNIQUE, gateway_ref TEXT, bank_ref TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS promises(id INTEGER PRIMARY KEY, case_id INTEGER, action_id INTEGER, about TEXT, due_on TEXT, check_on TEXT, basis TEXT, state TEXT, owner TEXT);
CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY, case_id INTEGER, text TEXT, second_text TEXT, move TEXT, model TEXT, ms TEXT, trace TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS utterances(id INTEGER PRIMARY KEY, case_id INTEGER, act TEXT, phrase TEXT, evidence TEXT, say TEXT, show TEXT, heard INTEGER DEFAULT 0, at TEXT);
CREATE TABLE IF NOT EXISTS gateway_events(event_id TEXT PRIMARY KEY, payload TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS photos(id INTEGER PRIMARY KEY, case_id INTEGER, order_id TEXT, print TEXT, doubts TEXT, notes TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS switch(id INTEGER PRIMARY KEY, stopped INTEGER, why TEXT, who TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, case_id INTEGER, promise_id INTEGER, text TEXT, at TEXT);
"""


class DB:
    """clock is a function, so tests and the demo can move time forward."""

    def __init__(self, path=":memory:", clock=datetime.now):
        self.c = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA journal_mode=WAL")
        self.c.execute("PRAGMA busy_timeout=3000")
        self.c.executescript(SCHEMA)
        self.clock = clock

    def now(self):
        return self.clock().isoformat(timespec="seconds")

    def today(self):
        return self.clock().date()

    def all(self, q, *a):
        return [dict(r) for r in self.c.execute(q, a)]

    def one(self, q, *a):
        r = self.c.execute(q, a).fetchone()
        return dict(r) if r else None

    def add(self, table, **kw):
        kw = {k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in kw.items()}
        return self.c.execute(f"INSERT INTO {table}({','.join(kw)}) VALUES({','.join('?' * len(kw))})", tuple(kw.values())).lastrowid

    def set(self, table, id_, **kw):
        self.c.execute(f"UPDATE {table} SET {','.join(k + '=?' for k in kw)} WHERE id=?", (*kw.values(), id_))

    @contextmanager
    def tx(self):
        """Takes the write lock first, so two workers cannot both decide that a refund is still owed."""
        self.c.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.c.execute("COMMIT")
        except BaseException:
            self.c.execute("ROLLBACK")
            raise
