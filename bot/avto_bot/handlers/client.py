"""Клиент: запись на диагностику (симптом -> авто -> фото/видео -> день -> время -> телефон),
лист ожидания, статус машины, согласование ремонта, оценка после «Готово»."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import ops, texts
from .. import schedule as sch
from ..config import Config
from ..db import Repo
from ..notifier import deliver, forward_media
from ..states import BookFlow, FeedbackFlow
from .common import edit_or_send, parse_d, parse_dt

router = Router(name="client")


def _mine(cfg: Config, b, user_id: int) -> bool:
    return b is not None and (b.user_id == user_id or cfg.is_admin(user_id))


@router.message(CommandStart())
@router.message(Command("menu"))
async def start(m: Message, cfg: Config, state: FSMContext):
    await state.clear()
    await m.answer(texts.welcome(cfg), reply_markup=kb.main_menu())


@router.callback_query(F.data == "menu")
async def menu(cb: CallbackQuery, cfg: Config, state: FSMContext):
    await state.set_state(None)
    await edit_or_send(cb, texts.welcome(cfg), kb.main_menu())
    await cb.answer()


@router.callback_query(F.data == "noop")
async def noop(cb: CallbackQuery):
    await cb.answer("👌")


@router.callback_query(F.data == "contacts")
async def contacts(cb: CallbackQuery, cfg: Config):
    await edit_or_send(cb, texts.contacts(cfg), kb.after_book(cfg))
    await cb.answer()


# ---------- запись: симптом -> авто -> медиа ----------
@router.message(Command("book"))
async def book_cmd(m: Message, cfg: Config, state: FSMContext):
    await state.set_state(None)
    await state.update_data(media=[], note="")
    await m.answer(texts.ask_symptom(), reply_markup=kb.symptoms(cfg))


@router.callback_query(F.data == "book")
async def book(cb: CallbackQuery, cfg: Config, state: FSMContext):
    await state.set_state(None)
    await state.update_data(media=[], note="")
    await edit_or_send(cb, texts.ask_symptom(), kb.symptoms(cfg))
    await cb.answer()


@router.callback_query(F.data.startswith("sym:"))
async def pick_symptom(cb: CallbackQuery, cfg: Config, state: FSMContext):
    sid = cb.data.split(":")[1]
    if sid not in cfg.symptoms:
        return await cb.answer("Нет такого пункта")
    await state.update_data(sym=sid)
    await state.set_state(BookFlow.car)
    await edit_or_send(cb, texts.ask_car(cfg, sid))
    await cb.answer()


@router.message(BookFlow.car, F.text)
async def got_car(m: Message, state: FSMContext):
    await state.update_data(car=m.text.strip()[:60], media=[], note="")
    await state.set_state(BookFlow.media)
    await m.answer(texts.ask_media(), reply_markup=kb.media_skip())


@router.message(BookFlow.media, F.photo | F.video | F.voice | F.video_note | F.text)
async def got_media(m: Message, state: FSMContext):
    data = await state.get_data()
    media, note = list(data.get("media") or []), data.get("note", "")
    if m.photo:
        media.append({"type": "photo", "file_id": m.photo[-1].file_id})
    elif m.video:
        media.append({"type": "video", "file_id": m.video.file_id})
    elif m.voice:
        media.append({"type": "voice", "file_id": m.voice.file_id})
    elif m.video_note:
        media.append({"type": "video", "file_id": m.video_note.file_id})
    text = (m.caption or m.text or "").strip()
    if text:
        note = (note + " " + text).strip()[:300]
    await state.update_data(media=media, note=note)
    reply = texts.media_ok(len(media)) if media else "✅ Записали описание. Можно добавить фото или видео."
    await m.answer(reply, reply_markup=kb.media_skip(1))


def _day_counts(cfg: Config, repo: Repo, sid: str):
    now = cfg.now()
    counts = {}
    for plus in range(cfg.booking_days):
        d = now.date() + timedelta(days=plus)
        counts[d] = len(sch.free_slots(cfg, repo.day(d), sid, d, now))
    first = sch.first_free(cfg, repo.day, sid, now)
    return counts, first


async def _show_days(target, cfg: Config, repo: Repo, state: FSMContext, edit: bool):
    sid = (await state.get_data()).get("sym")
    counts, first = _day_counts(cfg, repo, sid)
    far = sch.is_far(cfg, first)
    today = cfg.now().date()
    text = texts.slots_intro(cfg, sid, first, today)
    if far:
        text += "\n\n" + texts.far_note(first, today)
    markup = kb.days(cfg, today, counts, far)
    if edit:
        await edit_or_send(target, text, markup)
    else:
        await target.answer(text, reply_markup=markup)


@router.callback_query(F.data == "media:done")
async def media_done(cb: CallbackQuery, cfg: Config, repo: Repo, state: FSMContext):
    if not (await state.get_data()).get("sym"):
        return await book(cb, cfg, state)
    await state.set_state(None)
    await _show_days(cb, cfg, repo, state, edit=True)
    await cb.answer()


@router.callback_query(F.data == "book_days")
async def back_days(cb: CallbackQuery, cfg: Config, repo: Repo, state: FSMContext):
    if not (await state.get_data()).get("sym"):
        return await book(cb, cfg, state)
    await _show_days(cb, cfg, repo, state, edit=True)
    await cb.answer()


@router.callback_query(F.data.startswith("day:"))
async def pick_day(cb: CallbackQuery, cfg: Config, repo: Repo, state: FSMContext):
    sid = (await state.get_data()).get("sym")
    if not sid:
        return await book(cb, cfg, state)
    d = parse_d(cb.data.split(":")[1])
    times = [t for t, _ in sch.free_slots(cfg, repo.day(d), sid, d, cfg.now())]
    if not times:
        return await cb.answer(texts.no_slots(), show_alert=True)
    await edit_or_send(cb, texts.ask_slot(d, cfg.now().date()), kb.slots(times))
    await cb.answer()


@router.callback_query(F.data.startswith("slot:"))
async def pick_slot(cb: CallbackQuery, cfg: Config, state: FSMContext):
    data = await state.get_data()
    if not data.get("sym") or not data.get("car"):
        return await book(cb, cfg, state)
    start = parse_dt(cb.data.split(":")[1])
    await state.update_data(start=start.isoformat())
    await edit_or_send(cb, texts.confirm(cfg, data["sym"], data["car"], start, cfg.now().date(),
                                         len(data.get("media") or [])), kb.confirm())
    await cb.answer()


@router.callback_query(F.data == "bk:ok")
async def confirm(cb: CallbackQuery, cfg: Config, repo: Repo, state: FSMContext, bot: Bot):
    if not (await state.get_data()).get("phone"):
        await state.set_state(BookFlow.phone)
        await cb.message.answer(texts.ask_phone(), reply_markup=kb.phone_request())
        return await cb.answer()
    await _do_book(cb.message, cb.from_user, cfg, repo, state, bot)
    await cb.answer()


@router.message(BookFlow.phone)
async def got_phone(m: Message, cfg: Config, repo: Repo, state: FSMContext, bot: Bot):
    phone = m.contact.phone_number if m.contact else ("" if (m.text or "") == "Пропустить" else (m.text or "")[:20])
    await state.update_data(phone=phone or "-")
    await state.set_state(None)
    await _do_book(m, m.from_user, cfg, repo, state, bot)


async def _do_book(msg: Message, user, cfg: Config, repo: Repo, state: FSMContext, bot: Bot):
    data = await state.get_data()
    if not data.get("start") or not data.get("sym"):
        return await msg.answer(texts.ask_symptom(), reply_markup=kb.symptoms(cfg))
    try:
        b, notes = ops.book(repo, data["sym"], datetime.fromisoformat(data["start"]), user_id=user.id,
                            name=user.full_name or "Клиент", car=data.get("car", ""),
                            phone="" if data.get("phone") == "-" else data.get("phone", ""),
                            note=data.get("note", ""), media=data.get("media") or [])
    except ops.SlotBusy:
        await msg.answer("Это время только что заняли. Выберите другое.", reply_markup=kb.REMOVE)
        return await _show_days(msg, cfg, repo, state, edit=False)
    await state.update_data(start=None, media=[], note="")
    await msg.answer(texts.booked(cfg, b, cfg.now().date()), reply_markup=kb.REMOVE)
    await msg.answer("Статус ремонта придёт сюда.", reply_markup=kb.after_book(cfg))
    await deliver(bot, cfg, notes)
    if b.media:
        await forward_media(bot, cfg, b.media, f"📎 #{b.id} {b.car}: {cfg.symptoms[b.symptom_id].name}")


# ---------- лист ожидания ----------
@router.callback_query(F.data == "wl")
async def waitlist(cb: CallbackQuery, repo: Repo, state: FSMContext):
    data = await state.get_data()
    ops.join_waitlist(repo, cb.from_user.id, data.get("sym") or "other", data.get("car", ""))
    await cb.message.answer(texts.waitlist_ok(), reply_markup=kb.back_menu())
    await cb.answer()


@router.callback_query(F.data.startswith("wlt:"))
async def waitlist_take(cb: CallbackQuery, cfg: Config, repo: Repo, state: FSMContext, bot: Bot):
    start = parse_dt(cb.data.split(":")[1])
    w = next((x for x in repo.waiting() if x["user_id"] == cb.from_user.id), None)
    data = await state.get_data()
    sym = (w or {}).get("symptom_id") or data.get("sym") or "other"
    car = (w or {}).get("car") or data.get("car", "")
    try:
        b, notes = ops.book(repo, sym, start, user_id=cb.from_user.id, name=cb.from_user.full_name or "Клиент",
                            car=car, phone=data.get("phone", "") if data.get("phone") != "-" else "")
    except ops.SlotBusy:
        await edit_or_send(cb, "Окно уже заняли. Вы остаётесь в листе ожидания.")
        return await cb.answer()
    await edit_or_send(cb, texts.booked(cfg, b, cfg.now().date()), kb.after_book(cfg))
    await deliver(bot, cfg, notes)
    await cb.answer()


# ---------- статус машины ----------
@router.message(Command("my"))
async def my_cmd(m: Message, cfg: Config, repo: Repo):
    bs = repo.of_user(m.from_user.id)
    await m.answer("Ваши записи:" if bs else texts.my_empty(), reply_markup=kb.my_list(bs, cfg.now().date()))


@router.callback_query(F.data == "my")
async def my(cb: CallbackQuery, cfg: Config, repo: Repo):
    bs = repo.of_user(cb.from_user.id)
    await edit_or_send(cb, "Ваши записи:" if bs else texts.my_empty(), kb.my_list(bs, cfg.now().date()))
    await cb.answer()


@router.callback_query(F.data.startswith("mb:"))
async def my_booking(cb: CallbackQuery, cfg: Config, repo: Repo):
    b = repo.get(int(cb.data.split(":")[1]))
    if not _mine(cfg, b, cb.from_user.id):
        return await cb.answer("Запись не найдена")
    await edit_or_send(cb, texts.booking_card(cfg, b, cfg.now().date()), kb.my_card(b))
    await cb.answer()


@router.callback_query(F.data.startswith("cx:"))
async def cancel(cb: CallbackQuery, cfg: Config, repo: Repo, bot: Bot):
    bid = int(cb.data.split(":")[1])
    b = repo.get(bid)
    if not _mine(cfg, b, cb.from_user.id) or b.status != "booked":
        return await cb.answer("Нельзя отменить")
    notes = ops.cancel(repo, bid)
    await edit_or_send(cb, "❌ Запись отменена.", kb.back_menu())
    await deliver(bot, cfg, notes)
    await cb.answer()


# ---------- согласование ----------
@router.callback_query(F.data.startswith("ap:"))
async def approval(cb: CallbackQuery, cfg: Config, repo: Repo, bot: Bot):
    _, bid, decision = cb.data.split(":")
    b = repo.get(int(bid))
    if not _mine(cfg, b, cb.from_user.id) or b.approval != "pending":
        return await cb.answer("Уже отвечено")
    notes = ops.decide(repo, b.id, decision)
    await cb.message.edit_reply_markup(reply_markup=None)
    await cb.message.answer(texts.approved() if decision == "approved" else texts.call_me(cfg))
    await deliver(bot, cfg, notes)
    await cb.answer()
    if decision == "approved" and cfg.demo_mode and b.source == "demo":
        from .demo import continue_flow
        asyncio.create_task(continue_flow(bot, cfg, repo, b.id))


# ---------- оценка после «Готово» ----------
@router.callback_query(F.data.startswith("rt:"))
async def rating(cb: CallbackQuery, cfg: Config, repo: Repo, state: FSMContext, bot: Bot):
    _, bid, stars = cb.data.split(":")
    b = repo.get(int(bid))
    if not _mine(cfg, b, cb.from_user.id) or b.rating:
        return await cb.answer("Спасибо, оценка уже есть")
    notes = ops.rate(repo, b.id, int(stars))
    await cb.message.edit_reply_markup(reply_markup=None)
    if int(stars) == 5:
        await cb.message.answer(texts.rating_5(), reply_markup=kb.google_review(cfg))
    else:
        await state.update_data(fb=b.id)
        await state.set_state(FeedbackFlow.text)
        await cb.message.answer(texts.rating_low())
    await deliver(bot, cfg, notes)
    await cb.answer()


@router.message(FeedbackFlow.text, F.text)
async def feedback(m: Message, cfg: Config, repo: Repo, state: FSMContext, bot: Bot):
    bid = (await state.get_data()).get("fb")
    await state.set_state(None)
    if bid:
        await deliver(bot, cfg, ops.feedback_text(repo, bid, m.text.strip()[:1000]))
    await m.answer(texts.feedback_ok(), reply_markup=kb.main_menu())
