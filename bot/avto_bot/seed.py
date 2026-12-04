"""Демо-загрузка: ближайшие два рабочих дня заняты в обоих боксах (диагностика + ремонт),
чтобы ближайшее окно было далеко и бот предлагал «Лист ожидания»."""
from __future__ import annotations

from datetime import datetime, timedelta

from .db import Repo
from .schedule import Booking

# (бокс, время, минут, симптом, имя, авто)
DAY = [
    ("b1", "09:00", 180, "nostart", "Сергей (демо)", "Opel Astra 2011"),
    ("b1", "12:00", 180, "battery", "Ольга (демо)", "Kia Rio 2018"),
    ("b1", "15:00", 180, "check", "Павел (демо)", "Skoda Octavia 2014"),
    ("b2", "09:00", 180, "light", "Наталья (демо)", "Toyota Corolla 2010"),
    ("b2", "12:00", 180, "heater", "Виктор (демо)", "Ford Focus 2013"),
    ("b2", "15:00", 180, "window", "Денис (демо)", "Mazda 6 2009"),
]
BUSY_WORKDAYS = 2


def seed(repo: Repo) -> int:
    cfg = repo.cfg
    d, n, filled = cfg.now().date(), 0, 0
    while filled < BUSY_WORKDAYS:
        if any(b.hours(d) for b in cfg.bays):
            for bay, t, mins, sym, name, car in DAY:
                if cfg.bay(bay).hours(d) is None:
                    continue
                h, m = map(int, t.split(":"))
                repo.add(Booking(id=0, bay_id=bay, symptom_id=sym, start=datetime(d.year, d.month, d.day, h, m),
                                 duration=mins, name=name, car=car, phone="+375 29 000-00-00", source="admin"))
                n += 1
            filled += 1
        d += timedelta(days=1)
    return n


def seed_if_empty(repo: Repo) -> int:
    if repo.con.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]:
        return 0
    return seed(repo)
