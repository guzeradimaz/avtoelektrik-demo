"""Демо-команды (только при DEMO_MODE=1): режим мастера себе, сброс данных,
прогон статуса машины «Принята -> ... -> Готово» на своём чате."""
from __future__ import annotations

import asyncio

from aiogram import Bot, Router
from aiogram.filters import Command, Filter
from aiogram.types import Message

from .. import keyboards as kb
from .. import ops
from .. import schedule as sch
from ..config import Config
from ..db import Repo
from ..notifier import deliver
from ..seed import seed

router = Router(name="demo")

STEP_PAUSE = 2.5


class DemoOn(Filter):
    async def __call__(self, m: Message, cfg: Config) -> bool:
        return cfg.demo_mode


router.message.filter(DemoOn())

HELP = ("<b>Демо-команды</b>\n"
        "/demo_admin - режим мастера вкл/выкл\n"
        "/demo_flow - статус машины: принята → готово\n"
        "/demo_reset - сбросить записи\n"
        "/today - боксы на сегодня (мастер)\n"
        "/review - ответ на отзыв (мастер)")


@router.message(Command("demo"))
async def demo_help(m: Message):
    await m.answer(HELP)


@router.message(Command("demo_admin"))
async def demo_admin(m: Message, cfg: Config):
    uid = m.from_user.id
    if uid in cfg.admin_ids:
        cfg.admin_ids.discard(uid)
        await m.answer("Режим мастера выключен.", reply_markup=kb.main_menu())
    else:
        cfg.admin_ids.add(uid)
        await m.answer("🛠 Вы мастер (демо). Сюда придут новые записи и ответы клиентов.", reply_markup=kb.admin_menu())


@router.message(Command("demo_reset"))
async def demo_reset(m: Message, repo: Repo):
    repo.clear()
    n = seed(repo)
    await m.answer(f"Сбросил. Демо-записей: {n}.")


def _demo_booking(cfg: Config, repo: Repo, user_id: int, name: str):
    mine = [b for b in repo.of_user(user_id) if b.status == "booked"]
    if mine:
        return mine[0]
    start = sch.first_free(cfg, repo.day, "nostart")
    if not start:
        return None
    b, _ = ops.book(repo, "nostart", start, user_id=user_id, name=name, car="Skoda Octavia 2014 (демо)",
                    note="не заводится, стартер крутит", source="demo")
    return b


@router.message(Command("demo_flow"))
async def demo_flow(m: Message, cfg: Config, repo: Repo, bot: Bot):
    b = _demo_booking(cfg, repo, m.from_user.id, m.from_user.full_name or "Клиент")
    if not b:
        return await m.answer("Нет свободных окон для демо.")
    if b.source != "demo":
        b.source = "demo"
        repo.save(b)
    await m.answer(f"▶️ Демо: {b.car} приезжает на диагностику…")
    for st in ("accepted", "diag", "approval"):
        await asyncio.sleep(STEP_PAUSE)
        await deliver(bot, cfg, ops.set_stage(repo, b.id, st))
    # дальше - после «Согласен» (client.approval -> continue_flow)


async def continue_flow(bot: Bot, cfg: Config, repo: Repo, bid: int) -> None:
    for st in ("in_work", "ready"):
        await asyncio.sleep(STEP_PAUSE)
        await deliver(bot, cfg, ops.set_stage(repo, bid, st))
