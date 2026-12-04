"""SQLite-хранилище: записи на диагностику, лист ожидания, приватные отзывы владельцу.
Синхронный sqlite3: нагрузка у СТО крошечная."""
from __future__ import annotations

import json
import random
import sqlite3
import string
from dataclasses import fields
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import Config
from .schedule import Booking

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  bay_id TEXT NOT NULL,
  symptom_id TEXT NOT NULL,
  start TEXT NOT NULL,
  duration INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'booked',
  user_id INTEGER,
  name TEXT DEFAULT '',
  car TEXT DEFAULT '',
  phone TEXT DEFAULT '',
  note TEXT DEFAULT '',
  media TEXT DEFAULT '[]',
  stage TEXT,
  source TEXT DEFAULT 'tg',
  fault TEXT DEFAULT '',
  price INTEGER,
  approval TEXT,
  parts_date TEXT DEFAULT '',
  rating INTEGER,
  code TEXT DEFAULT '',
  created TEXT
);
CREATE INDEX IF NOT EXISTS ix_b_start ON bookings(start);
CREATE TABLE IF NOT EXISTS waitlist (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  symptom_id TEXT NOT NULL,
  car TEXT DEFAULT '',
  status TEXT DEFAULT 'waiting',
  created TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  booking_id INTEGER,
  user_id INTEGER,
  rating INTEGER,
  text TEXT DEFAULT '',
  created TEXT
);
"""

_JSON = ("media",)


def _row_to_booking(r: sqlite3.Row) -> Booking:
    d = dict(r)
    d.pop("created", None)
    d["start"] = datetime.fromisoformat(d["start"])
    for k in _JSON:
        d[k] = json.loads(d[k] or "[]")
    return Booking(**d)


def _code() -> str:
    return "".join(random.choices(string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789", k=5))


class Repo:
    def __init__(self, cfg: Config, path: str | None = None):
        self.cfg = cfg
        path = path or cfg.db_path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)

    @staticmethod
    def _val(col, v):
        if col == "start":
            return v.isoformat()
        if col in _JSON:
            return json.dumps(v, ensure_ascii=False)
        return v

    # ---------- bookings ----------
    def add(self, b: Booking) -> Booking:
        b.code = b.code or _code()
        cols = [f.name for f in fields(Booking) if f.name != "id"]
        cur = self.con.execute(
            f"INSERT INTO bookings ({','.join(cols)}, created) VALUES ({','.join('?' * len(cols))}, ?)",
            [self._val(c, getattr(b, c)) for c in cols] + [self.cfg.now().isoformat()],
        )
        self.con.commit()
        b.id = cur.lastrowid
        return b

    def save(self, *bs: Booking) -> None:
        cols = [f.name for f in fields(Booking) if f.name != "id"]
        for b in bs:
            self.con.execute(f"UPDATE bookings SET {','.join(c + '=?' for c in cols)} WHERE id=?",
                             [self._val(c, getattr(b, c)) for c in cols] + [b.id])
        self.con.commit()

    def get(self, bid: int) -> Booking | None:
        r = self.con.execute("SELECT * FROM bookings WHERE id=?", (bid,)).fetchone()
        return _row_to_booking(r) if r else None

    def by_code(self, code: str) -> Booking | None:
        r = self.con.execute("SELECT * FROM bookings WHERE code=?", (code.strip().upper(),)).fetchone()
        return _row_to_booking(r) if r else None

    def day(self, d: date) -> list[Booking]:
        a = datetime.combine(d, datetime.min.time())
        rows = self.con.execute("SELECT * FROM bookings WHERE start>=? AND start<? ORDER BY start",
                                (a.isoformat(), (a + timedelta(days=1)).isoformat())).fetchall()
        return [_row_to_booking(r) for r in rows]

    def of_user(self, user_id: int) -> list[Booking]:
        rows = self.con.execute("SELECT * FROM bookings WHERE user_id=? AND status IN ('booked','in_work') ORDER BY start",
                                (user_id,)).fetchall()
        return [_row_to_booking(r) for r in rows]

    def in_work(self) -> list[Booking]:
        rows = self.con.execute("SELECT * FROM bookings WHERE status='in_work' ORDER BY start").fetchall()
        return [_row_to_booking(r) for r in rows]

    def clear(self) -> None:
        for t in ("bookings", "waitlist", "feedback"):
            self.con.execute(f"DELETE FROM {t}")
        self.con.commit()

    # ---------- лист ожидания ----------
    def add_wait(self, user_id: int, symptom_id: str, car: str) -> int:
        old = self.con.execute("SELECT id FROM waitlist WHERE user_id=? AND status='waiting'", (user_id,)).fetchone()
        if old:
            self.con.execute("UPDATE waitlist SET symptom_id=?, car=? WHERE id=?", (symptom_id, car, old[0]))
            self.con.commit()
            return old[0]
        cur = self.con.execute("INSERT INTO waitlist (user_id,symptom_id,car,created) VALUES (?,?,?,?)",
                               (user_id, symptom_id, car, self.cfg.now().isoformat()))
        self.con.commit()
        return cur.lastrowid

    def waiting(self) -> list[dict]:
        return [dict(r) for r in self.con.execute("SELECT * FROM waitlist WHERE status='waiting' ORDER BY id")]

    def close_wait(self, user_id: int) -> None:
        self.con.execute("UPDATE waitlist SET status='done' WHERE user_id=? AND status='waiting'", (user_id,))
        self.con.commit()

    # ---------- приватные отзывы ----------
    def add_feedback(self, booking_id: int, user_id: int, rating: int, text: str = "") -> int:
        cur = self.con.execute("INSERT INTO feedback (booking_id,user_id,rating,text,created) VALUES (?,?,?,?,?)",
                               (booking_id, user_id, rating, text, self.cfg.now().isoformat()))
        self.con.commit()
        return cur.lastrowid

    def feedback(self) -> list[dict]:
        return [dict(r) for r in self.con.execute("SELECT * FROM feedback ORDER BY id")]
