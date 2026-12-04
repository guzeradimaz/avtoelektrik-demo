"""Тексты бота (HTML). Короткие: до 3 строк на сообщение там, где это возможно."""
from __future__ import annotations

from datetime import date, datetime
from html import escape as e

from .config import Config
from .schedule import Booking

WD = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
WD_FULL = ["понедельник", "вторник", "среду", "четверг", "пятницу", "субботу", "воскресенье"]
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
          "октября", "ноября", "декабря"]


def hm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def day_label(d: date, today: date) -> str:
    if d == today:
        return "сегодня"
    if (d - today).days == 1:
        return "завтра"
    return f"{WD[d.weekday()]}, {d.day} {MONTHS[d.month - 1]}"


def when(dt: datetime, today: date) -> str:
    return f"{day_label(dt.date(), today)} в {hm(dt)}"


def stage_title(cfg: Config, stage: str | None) -> str:
    return cfg.stage(stage)["title"] if stage in cfg.stage_ids else "Записан"


def welcome(cfg: Config) -> str:
    b = cfg.business
    return (f"⚡ <b>{e(b['full_name'])}</b> · {e(b['address'])}\n"
            "Запишитесь на диагностику: время, бокс и статус ремонта - здесь.")


def ask_symptom() -> str:
    return "Что с машиной?"


def ask_car(cfg: Config, sid: str) -> str:
    s = cfg.symptoms[sid]
    return f"{s.emoji} <b>{e(s.name)}</b>\n🚗 Марка, модель и год?\n<i>Например: Skoda Octavia 2014</i>"


def ask_media() -> str:
    return ("📎 Пришлите фото приборки или видео со звуком.\n"
            "Мастер посмотрит заранее - не придётся объяснять по телефону.")


def media_ok(n: int) -> str:
    return f"✅ Получили ({n}). Можно ещё или дальше."


def slots_intro(cfg: Config, sid: str, first: datetime | None, today: date) -> str:
    s = cfg.symptoms[sid]
    head = f"🔍 Диагностика ~{s.duration} мин · {s.price_text}\n"
    if not first:
        return head + "Свободных окон на ближайшие дни нет."
    return head + f"Ближайшее окно: <b>{when(first, today)}</b>. Выберите день:"


def far_note(first: datetime | None, today: date) -> str:
    when_txt = f"ближайшее окно - {day_label(first.date(), today)}" if first else "окон пока нет"
    return f"⏳ Сейчас {when_txt}.\n<b>Лист ожидания:</b> сообщим, если освободится раньше."


def waitlist_ok() -> str:
    return "📝 Вы в листе ожидания. Освободится окно раньше - напишем сюда первым."


def waitlist_slot(cfg: Config, start: datetime, today: date) -> str:
    return f"🟢 Освободилось окно: <b>{when(start, today)}</b>.\nЗаписать вас?"


def ask_slot(d: date, today: date) -> str:
    return f"Свободное время на {day_label(d, today)}.\nБокс подберём сами."


def no_slots() -> str:
    return "На этот день окон нет. Выберите другой."


def confirm(cfg: Config, sid: str, car: str, start: datetime, today: date, media: int) -> str:
    s = cfg.symptoms[sid]
    m = f" · 📎 {media}" if media else ""
    return (f"<b>Проверьте запись</b>\n{s.emoji} {e(s.short)} · 🚗 {e(car)}{m}\n"
            f"🕒 {when(start, today)}, ~{s.duration} мин · {s.price_text}")


def ask_phone() -> str:
    return "📞 Номер для связи? Позвоним, только если что-то изменится."


def booked(cfg: Config, b: Booking, today: date) -> str:
    biz = cfg.business
    return (f"✅ Ждём вас <b>{when(b.start, today)}</b>, {e(cfg.bay(b.bay_id).name)}.\n"
            f"📍 {e(biz['city'])}, {e(biz['address'])}\n🧭 {e(biz['how_to_get'])}")


def stage_msg(cfg: Config, b: Booking, stage: str, today: date) -> str:
    s = cfg.stage(stage)
    idx = cfg.stage_ids.index(stage)
    bar = "".join("●" if i <= idx else "○" for i in range(len(cfg.statuses)))
    msg = f"{s['emoji']} <b>{e(s['title'])}</b> · {e(b.car)}\n"
    if stage == "approval":
        msg += f"Неисправность: <b>{e(b.fault)}</b>\nЦена: <b>~{b.price} BYN</b> (работа и деталь, примерно)"
    elif stage == "parts" and b.parts_date:
        d = date.fromisoformat(b.parts_date)
        msg += f"Ждём запчасть, ориентир - <b>{day_label(d, today)}</b>."
    else:
        msg += e(s["text"])
    msg += f"\n{bar}"
    if stage == "ready":
        msg += f"\n📍 {e(cfg.business['address'])}"
    return msg


def approved() -> str:
    return "👍 Согласовано. Мастер приступает."


def call_me(cfg: Config) -> str:
    return f"📞 Хорошо, ждём звонка: {e(cfg.business['phone'])}"


def ask_rating() -> str:
    return "Как всё прошло? Оцените визит:"


def rating_5() -> str:
    return "Спасибо! Если не сложно, повторите оценку в Google - так нас найдут другие водители."


def rating_low() -> str:
    return "Спасибо за честность. Что пошло не так? Напишите - прочитает только владелец."


def feedback_ok() -> str:
    return "Передали владельцу. Он свяжется с вами."


def my_empty() -> str:
    return "Активных записей нет."


def booking_card(cfg: Config, b: Booking, today: date) -> str:
    s = cfg.symptoms[b.symptom_id]
    return (f"<b>{when(b.start, today)}</b> · {e(cfg.bay(b.bay_id).name)}\n"
            f"{s.emoji} {e(s.short)} · 🚗 {e(b.car)}\nСтатус: {e(stage_title(cfg, b.stage))}")


def contacts(cfg: Config) -> str:
    b = cfg.business
    return (f"📍 {e(b['city'])}, {e(b['address'])}\n🧭 {e(b['how_to_get'])}\n"
            f"🕒 {e(b['hours_text'])}\n📞 {e(b['phone'])} ({e(b['messengers'])})")


# ---------- мастер ----------
def _src(b: Booking) -> str:
    return {"web": "с сайта", "admin": "по телефону", "demo": "демо"}.get(b.source, "из бота")


def admin_new(cfg: Config, b: Booking, today: date) -> str:
    s = cfg.symptoms[b.symptom_id]
    note = f"\n💬 {e(b.note)}" if b.note else ""
    media = f" · 📎 {len(b.media)}" if b.media else ""
    return (f"🆕 Запись {_src(b)}: <b>{when(b.start, today)}</b>, {e(cfg.bay(b.bay_id).name)}\n"
            f"{s.emoji} {e(s.name)} · 🚗 {e(b.car)}{media}\n👤 {e(b.name)} {e(b.phone)}{note}")


def admin_cancel(cfg: Config, b: Booking, today: date, waitlisted: int) -> str:
    tail = f"\nЛист ожидания: предложили окно {waitlisted} клиент(ам)." if waitlisted else ""
    return f"❌ {e(b.name)} отменил запись {when(b.start, today)}{tail}"


def admin_approval(cfg: Config, b: Booking, decision: str) -> str:
    if decision == "approved":
        return f"✅ {e(b.name)} согласен: {e(b.fault)}, ~{b.price} BYN ({e(b.car)}). Можно начинать."
    return f"📞 {e(b.name)} позвонит по ремонту ({e(b.car)}). Номер: {e(b.phone) or 'в карточке'}"


def admin_rating(b: Booking, stars: int) -> str:
    return (f"⚠️ Оценка {stars}★ от {e(b.name)} ({e(b.car)}) - в Google не ушла.\n"
            f"Позвоните клиенту: {e(b.phone) or 'номер в карточке'}")


def admin_feedback(b: Booking, text: str) -> str:
    return f"💬 {e(b.name)} ({b.rating}★): «{e(text)}»"


def board(cfg: Config, day: list[Booking], load: dict[str, int], d: date, today: date) -> str:
    out = [f"📋 <b>Боксы на {day_label(d, today)}</b>"]
    for bay in cfg.bays:
        items = [b for b in day if b.bay_id == bay.id and b.status != "cancelled"]
        out.append(f"\n<b>{e(bay.name)}</b> · загрузка {load.get(bay.id, 0)}%")
        if not items:
            out.append("  свободен")
        for b in items:
            mark = {"in_work": "🔧", "done": "✅"}.get(b.status, "🕒")
            st = f" · {e(stage_title(cfg, b.stage))}" if b.stage else ""
            out.append(f"  {mark} {hm(b.start)}-{hm(b.end)} {e(b.car)} ({e(cfg.symptoms[b.symptom_id].short)}){st}")
    return "\n".join(out)


def admin_card(cfg: Config, b: Booking, today: date) -> str:
    s = cfg.symptoms[b.symptom_id]
    extra = ""
    if b.fault:
        extra += f"\n🧾 {e(b.fault)}, ~{b.price} BYN · " + {"approved": "согласовано", "call": "ждём звонка",
                                                           "pending": "ждём ответа"}.get(b.approval or "", "-")
    note = f"\n💬 {e(b.note)}" if b.note else ""
    return (f"#{b.id} · <b>{when(b.start, today)}</b> · {e(cfg.bay(b.bay_id).name)}\n"
            f"{s.emoji} {e(s.name)} · 🚗 {e(b.car)}\n👤 {e(b.name)} {e(b.phone)}{note}\n"
            f"Статус: {e(stage_title(cfg, b.stage) if b.stage else 'ещё не приехал')}{extra}")


def ask_fault(cfg: Config) -> str:
    df = cfg.raw.get("demo_fault", {})
    return (f"📝 Неисправность и цена одной строкой:\n<i>{e(df.get('name', 'Датчик'))}, {df.get('price', 90)}</i>")


def ask_parts() -> str:
    return "📦 Когда ждём запчасть?"


def review_ask() -> str:
    return "✍️ Вставьте текст отзыва - предложу 2 варианта ответа.\nИли возьмите пример ниже."


def review_variants(mode: str, variants: list[str]) -> list[str]:
    tag = {"ai": "Claude", "example": "пример"}.get(mode, "шаблон")
    return [f"<b>Вариант {i + 1}</b> <i>({tag})</i>\n\n{e(v)}" for i, v in enumerate(variants)]


def review_quote(ex: dict) -> str:
    return f"{'★' * ex['stars']}{'☆' * (5 - ex['stars'])}\n«{e(ex['text'])}»"
