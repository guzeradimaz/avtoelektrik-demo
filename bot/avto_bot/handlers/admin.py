"""Мастер: боксы на день (/today), карточка машины со сменой статуса
(«Нужно согласовать» с ценой, «Ждём запчасть» с датой), помощник ответов на отзывы."""
from __future__ import annotations

import re
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .. import ops, reviews, texts
from .. import schedule as sch
from ..config import Config
from ..db import Repo
from ..notifier import deliver
from ..states import AdminFlow
from .common import IsAdmin, edit_or_send

router = Router(name="admin")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

PANEL = "🛠 <b>Панель мастера</b>"


@router.message(Command("admin"))
async def admin(m: Message, state: FSMContext):
    await state.set_state(None)
    await m.answer(PANEL, reply_markup=kb.admin_menu())


@router.callback_query(F.data == "adm:menu")
async def admin_cb(cb: CallbackQuery, state: FSMContext):
    await state.set_state(None)
    await edit_or_send(cb, PANEL, kb.admin_menu())
    await cb.answer()


def _board(cfg: Config, repo: Repo, plus_days: int = 0):
    today = cfg.now().date()
    d = today + timedelta(days=plus_days)
    day = repo.day(d)
    return texts.board(cfg, day, sch.day_load(cfg, day, d), d, today), kb.admin_day(day)


@router.message(Command("today"))
async def today_cmd(m: Message, cfg: Config, repo: Repo):
    text, markup = _board(cfg, repo)
    await m.answer(text, reply_markup=markup)


@router.callback_query(F.data.in_({"adm:today", "adm:tomorrow"}))
async def today_cb(cb: CallbackQuery, cfg: Config, repo: Repo):
    text, markup = _board(cfg, repo, 1 if cb.data == "adm:tomorrow" else 0)
    await edit_or_send(cb, text, markup)
    await cb.answer()


@router.callback_query(F.data == "adm:work")
async def in_work(cb: CallbackQuery, repo: Repo):
    bs = repo.in_work()
    await edit_or_send(cb, "🔧 Машины в работе:" if bs else "Сейчас машин в работе нет.", kb.admin_day(bs))
    await cb.answer()


async def _card(target: CallbackQuery | Message, cfg: Config, b, tail: str = ""):
    text = texts.admin_card(cfg, b, cfg.now().date()) + tail
    if isinstance(target, CallbackQuery):
        await edit_or_send(target, text, kb.admin_card(cfg, b))
    else:
        await target.answer(text, reply_markup=kb.admin_card(cfg, b))


@router.callback_query(F.data.startswith("adm:b:"))
async def card(cb: CallbackQuery, cfg: Config, repo: Repo):
    b = repo.get(int(cb.data.split(":")[2]))
    if not b:
        return await cb.answer("Нет записи")
    await _card(cb, cfg, b)
    await cb.answer()


def _tail(b) -> str:
    return "\n<i>Клиенту ушло уведомление.</i>" if b.user_id else "\n<i>Клиент без Telegram - позвоните ему.</i>"


@router.callback_query(F.data.startswith("st:"))
async def set_stage(cb: CallbackQuery, cfg: Config, repo: Repo, bot: Bot, state: FSMContext):
    _, bid, stage = cb.data.split(":")
    b = repo.get(int(bid))
    if not b:
        return await cb.answer("Нет записи")
    if stage == "approval":  # сначала спрашиваем неисправность и цену
        await state.update_data(fault_bid=b.id)
        await state.set_state(AdminFlow.fault)
        await cb.message.answer(texts.ask_fault(cfg), reply_markup=kb.fault_example(cfg, b))
        return await cb.answer()
    if stage == "parts":
        await cb.message.answer(texts.ask_parts(), reply_markup=kb.parts_days(b, cfg.now().date()))
        return await cb.answer()
    notes = ops.set_stage(repo, b.id, stage)
    b = repo.get(b.id)
    await _card(cb, cfg, b, _tail(b))
    await deliver(bot, cfg, notes)
    await cb.answer()


async def _approval(target, cfg: Config, repo: Repo, bot: Bot, bid: int, fault: str | None, price: int | None):
    notes = ops.set_stage(repo, bid, "approval", fault=fault, price=price)
    b = repo.get(bid)
    await _card(target, cfg, b, _tail(b))
    await deliver(bot, cfg, notes)


@router.callback_query(F.data.startswith("fx:"))
async def fault_example(cb: CallbackQuery, cfg: Config, repo: Repo, bot: Bot, state: FSMContext):
    await state.set_state(None)
    await _approval(cb.message, cfg, repo, bot, int(cb.data.split(":")[1]), None, None)
    await cb.answer()


def parse_fault(text: str) -> tuple[str, int | None]:
    """«Датчик коленвала, 95» -> ("Датчик коленвала", 95). Цена - последнее число в строке."""
    m = re.search(r"(\d[\d\s]*)\s*(byn|руб|р\.?)?\s*$", text.strip(), re.I)
    if not m:
        return text.strip(), None
    price = int(re.sub(r"\s", "", m.group(1)))
    name = text[:m.start()].strip(" ,-:")
    return name or text.strip(), price


@router.message(AdminFlow.fault, F.text)
async def fault_text(m: Message, cfg: Config, repo: Repo, bot: Bot, state: FSMContext):
    bid = (await state.get_data()).get("fault_bid")
    fault, price = parse_fault(m.text)
    if price is None:
        return await m.answer("Не вижу цену. Пример: <i>Датчик коленвала, 95</i>")
    await state.set_state(None)
    await _approval(m, cfg, repo, bot, bid, fault[:80], price)


@router.callback_query(F.data.startswith("pt:"))
async def parts(cb: CallbackQuery, cfg: Config, repo: Repo, bot: Bot):
    _, bid, days = cb.data.split(":")
    notes = ops.set_stage(repo, int(bid), "parts", parts_date=cfg.now().date() + timedelta(days=int(days)))
    b = repo.get(int(bid))
    await _card(cb, cfg, b, _tail(b))
    await deliver(bot, cfg, notes)
    await cb.answer()


# ---------- отзывы ----------
async def _review_start(msg: Message, cfg: Config, state: FSMContext):
    await state.set_state(AdminFlow.review)
    await msg.answer(texts.review_ask(), reply_markup=kb.review_examples(cfg))


@router.message(Command("review"))
async def review_cmd(m: Message, cfg: Config, state: FSMContext):
    await _review_start(m, cfg, state)


@router.callback_query(F.data == "adm:review")
async def review_cb(cb: CallbackQuery, cfg: Config, state: FSMContext):
    await _review_start(cb.message, cfg, state)
    await cb.answer()


@router.callback_query(F.data.startswith("rv:"))
async def review_example(cb: CallbackQuery, cfg: Config, state: FSMContext):
    ex = reviews.example(cfg, cb.data.split(":")[1])
    if not ex:
        return await cb.answer("Нет примера")
    await state.set_state(None)
    await cb.message.answer(texts.review_quote(ex))
    for v in texts.review_variants("example", ex["replies"]):
        await cb.message.answer(v)
    await cb.message.answer("Скопируйте вариант в ответ на отзыв в Google Картах.", reply_markup=kb.admin_menu())
    await cb.answer()


@router.message(AdminFlow.review, F.text)
async def review_text(m: Message, cfg: Config, state: FSMContext, ai_client=None):
    await state.set_state(None)
    await m.bot.send_chat_action(m.chat.id, "typing")
    s = await reviews.suggest(m.text, cfg, ai_client)
    for v in texts.review_variants(s.mode, s.variants):
        await m.answer(v)
    await m.answer("Скопируйте вариант в ответ на отзыв в Google Картах.", reply_markup=kb.admin_menu())
