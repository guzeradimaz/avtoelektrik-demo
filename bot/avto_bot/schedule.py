"""Расписание боксов: свободные окна под диагностику с учётом её длительности и числа боксов,
ближайшее окно и «лист ожидания», если оно далеко.

Чистые функции над списком Booking, без БД и Telegram. Все даты - местное время без tzinfo.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .config import Config

ACTIVE = ("booked", "in_work")  # занимают бокс


@dataclass
class Booking:
    id: int
    bay_id: str
    symptom_id: str
    start: datetime
    duration: int
    status: str = "booked"  # booked | in_work | done | cancelled
    user_id: int | None = None
    name: str = ""
    car: str = ""
    phone: str = ""
    note: str = ""  # описание симптома своими словами
    media: list[dict] = field(default_factory=list)  # [{type: photo|video|voice, file_id}]
    stage: str | None = None
    source: str = "tg"  # tg | web | admin | demo
    fault: str = ""  # что нашли на диагностике
    price: int | None = None  # цена ремонта на согласовании
    approval: str | None = None  # pending | approved | call
    parts_date: str = ""  # когда ждём запчасть (YYYY-MM-DD)
    rating: int | None = None
    code: str = ""  # короткий код записи для сайта

    @property
    def end(self) -> datetime:
        return self.start + timedelta(minutes=self.duration)

    @property
    def active(self) -> bool:
        return self.status in ACTIVE


def _overlap(a0: datetime, a1: datetime, b0: datetime, b1: datetime) -> bool:
    return a0 < b1 and b0 < a1


def bay_is_free(cfg: Config, bookings: list[Booking], bay_id: str, start: datetime, minutes: int,
                ignore: int | None = None) -> bool:
    hours = cfg.bay(bay_id).hours(start.date())
    end = start + timedelta(minutes=minutes)
    if not hours or start < hours[0] or end > hours[1]:
        return False
    return not any(b.id != ignore and b.bay_id == bay_id and b.active and _overlap(start, end, b.start, b.end)
                   for b in bookings)


def pick_bay(cfg: Config, bookings: list[Booking], symptom_id: str, start: datetime) -> str | None:
    dur = cfg.symptoms[symptom_id].duration
    return next((b.id for b in cfg.bays if bay_is_free(cfg, bookings, b.id, start, dur)), None)


def free_slots(cfg: Config, bookings: list[Booking], symptom_id: str, day: date,
               now: datetime | None = None) -> list[tuple[datetime, str]]:
    """Время начала, когда хотя бы один бокс свободен на всю длительность диагностики."""
    now = now or cfg.now()
    earliest = now + timedelta(minutes=cfg.min_lead)
    opens = [h for h in (b.hours(day) for b in cfg.bays) if h]
    if not opens:
        return []
    t, last = min(h[0] for h in opens), max(h[1] for h in opens)
    out: list[tuple[datetime, str]] = []
    while t < last:
        if t >= earliest:
            bay = pick_bay(cfg, bookings, symptom_id, t)
            if bay:
                out.append((t, bay))
        t += timedelta(minutes=cfg.step)
    return out


def first_free(cfg: Config, day_bookings, symptom_id: str, now: datetime | None = None) -> datetime | None:
    """Ближайшее свободное окно в горизонте записи. day_bookings(date) -> list[Booking]."""
    now = now or cfg.now()
    for plus in range(cfg.booking_days):
        d = now.date() + timedelta(days=plus)
        free = free_slots(cfg, day_bookings(d), symptom_id, d, now)
        if free:
            return free[0][0]
    return None


def is_far(cfg: Config, slot: datetime | None, now: datetime | None = None) -> bool:
    """Ближайшее окно далеко (или его нет) - предлагаем лист ожидания."""
    now = now or cfg.now()
    return slot is None or (slot.date() - now.date()).days >= cfg.waitlist_after_days


def day_load(cfg: Config, bookings: list[Booking], day: date) -> dict[str, int]:
    """Загрузка боксов за день, % от рабочего времени."""
    out = {}
    for bay in cfg.bays:
        h = bay.hours(day)
        if not h:
            out[bay.id] = 0
            continue
        total = (h[1] - h[0]).total_seconds() / 60
        busy = sum(b.duration for b in bookings if b.bay_id == bay.id and b.active and b.start.date() == day)
        out[bay.id] = round(100 * busy / total) if total else 0
    return out
