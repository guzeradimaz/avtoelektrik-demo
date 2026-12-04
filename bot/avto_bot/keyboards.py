"""Инлайн-клавиатуры. callback_data короткие: префикс:аргументы."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from aiogram.types import (InlineKeyboardButton as B, InlineKeyboardMarkup as M, KeyboardButton,
                           ReplyKeyboardMarkup, ReplyKeyboardRemove)

from .config import Config
from .schedule import Booking
from .texts import WD, day_label, hm

REMOVE = ReplyKeyboardRemove()


def _rows(btns: list[B], n: int) -> list[list[B]]:
    return [btns[i:i + n] for i in range(0, len(btns), n)]


def main_menu() -> M:
    return M(inline_keyboard=[
        [B(text="🗓 Записаться на диагностику", callback_data="book")],
        [B(text="🚗 Статус машины", callback_data="my"), B(text="📍 Как заехать", callback_data="contacts")],
    ])


def back_menu() -> M:
    return M(inline_keyboard=[[B(text="‹ Меню", callback_data="menu")]])


def symptoms(cfg: Config) -> M:
    btns = [B(text=s.label, callback_data=f"sym:{s.id}") for s in cfg.symptoms.values()]
    return M(inline_keyboard=_rows(btns, 2) + [[B(text="‹ Меню", callback_data="menu")]])


def media_skip(n: int = 0) -> M:
    return M(inline_keyboard=[[B(text="Дальше ›" if n else "Пропустить ›", callback_data="media:done")]])


def days(cfg: Config, today: date, counts: dict[date, int], far: bool, prefix: str = "day") -> M:
    btns = []
    for i in range(cfg.booking_days):
        d = today + timedelta(days=i)
        n = counts.get(d, 0)
        if not n:
            continue
        label = day_label(d, today) if i < 2 else f"{WD[d.weekday()]} {d.day:02d}.{d.month:02d}"
        btns.append(B(text=label, callback_data=f"{prefix}:{d:%Y%m%d}"))
    rows = _rows(btns, 3)
    if far:
        rows.append([B(text="⏳ Лист ожидания", callback_data="wl")])
    return M(inline_keyboard=rows + [[B(text="‹ Меню", callback_data="menu")]])


def slots(times: list[datetime], prefix: str = "slot", back: str = "book_days") -> M:
    btns = [B(text=hm(t), callback_data=f"{prefix}:{t:%Y%m%d%H%M}") for t in times[:20]]
    return M(inline_keyboard=_rows(btns, 4) + [[B(text="‹ Другой день", callback_data=back)]])


def confirm() -> M:
    return M(inline_keyboard=[[B(text="✅ Записаться", callback_data="bk:ok")],
                              [B(text="‹ Другое время", callback_data="book_days")]])


def phone_request() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📞 Отправить номер", request_contact=True)],
                                         [KeyboardButton(text="Пропустить")]],
                               resize_keyboard=True, one_time_keyboard=True)


def after_book(cfg: Config) -> M:
    return M(inline_keyboard=[[B(text="🗺 Открыть на карте", url=cfg.business["maps"]["google"])],
                              [B(text="‹ Меню", callback_data="menu")]])


def waitlist_offer(start: datetime) -> M:
    return M(inline_keyboard=[[B(text=f"✅ Записаться на {hm(start)}", callback_data=f"wlt:{start:%Y%m%d%H%M}")],
                              [B(text="Не подходит", callback_data="noop")]])


def approval(b: Booking) -> M:
    return M(inline_keyboard=[[B(text="✅ Согласен", callback_data=f"ap:{b.id}:approved"),
                               B(text="📞 Позвоню", callback_data=f"ap:{b.id}:call")]])


def rating(b: Booking) -> M:
    return M(inline_keyboard=[[B(text="★" * i if i in (1, 5) else str(i), callback_data=f"rt:{b.id}:{i}") for i in range(1, 6)]])


def google_review(cfg: Config) -> M:
    return M(inline_keyboard=[[B(text="⭐ Оставить отзыв в Google", url=cfg.google_review_url)],
                              [B(text="‹ Меню", callback_data="menu")]])


def my_list(bs: list[Booking], today: date) -> M:
    rows = [[B(text=f"{day_label(b.start.date(), today)} {hm(b.start)} · {b.car[:18]}", callback_data=f"mb:{b.id}")] for b in bs]
    return M(inline_keyboard=rows + [[B(text="‹ Меню", callback_data="menu")]])


def my_card(b: Booking) -> M:
    rows = []
    if b.status == "booked":
        rows.append([B(text="❌ Отменить запись", callback_data=f"cx:{b.id}")])
    rows.append([B(text="‹ Меню", callback_data="menu")])
    return M(inline_keyboard=rows)


# ---------- мастер ----------
def admin_menu() -> M:
    return M(inline_keyboard=[
        [B(text="📋 Боксы сегодня", callback_data="adm:today"), B(text="Завтра", callback_data="adm:tomorrow")],
        [B(text="🔧 В работе", callback_data="adm:work")],
        [B(text="✍️ Ответ на отзыв", callback_data="adm:review")],
    ])


def admin_day(bs: list[Booking]) -> M:
    rows = [[B(text=f"{hm(b.start)} · {b.car[:22]}", callback_data=f"adm:b:{b.id}")] for b in bs if b.status != "cancelled"]
    return M(inline_keyboard=rows[:20] + [[B(text="‹ Панель", callback_data="adm:menu")]])


def admin_card(cfg: Config, b: Booking) -> M:
    ids = cfg.stage_ids
    cur = ids.index(b.stage) if b.stage in ids else -1
    btns = [B(text=("✅ " if s["id"] == "ready" else "→ ") + s["title"], callback_data=f"st:{b.id}:{s['id']}")
            for s in cfg.statuses[cur + 1:]]
    return M(inline_keyboard=_rows(btns, 2) + [[B(text="‹ Боксы", callback_data="adm:today")]])


def parts_days(b: Booking, today: date) -> M:
    btns = [B(text=day_label(today + timedelta(days=n), today), callback_data=f"pt:{b.id}:{n}") for n in (1, 2, 3, 5)]
    return M(inline_keyboard=_rows(btns, 2))


def fault_example(cfg: Config, b: Booking) -> M:
    df = cfg.raw.get("demo_fault", {})
    return M(inline_keyboard=[[B(text=f"{df.get('name', 'Датчик')[:30]}, {df.get('price', 90)}", callback_data=f"fx:{b.id}")]])


def review_examples(cfg: Config) -> M:
    rows = [[B(text=ex["label"], callback_data=f"rv:{ex['id']}")] for ex in cfg.review_examples]
    return M(inline_keyboard=rows + [[B(text="‹ Панель", callback_data="adm:menu")]])
