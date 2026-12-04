"""Отправка уведомлений из ops.Notice: клиенту в его чат, мастерам - всем ADMIN_IDS."""
from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from . import keyboards as kb
from . import texts
from .config import Config
from .ops import Notice

log = logging.getLogger(__name__)


async def safe_send(bot: Bot, chat_id: int, text: str, markup=None) -> bool:
    try:
        await bot.send_message(chat_id, text, reply_markup=markup)
        return True
    except TelegramAPIError as exc:  # клиент заблокировал бота и т.п.
        log.warning("send to %s failed: %s", chat_id, exc)
        return False


def render(cfg: Config, n: Notice) -> list[tuple[str, object | None]]:
    """Одно уведомление может стать несколькими сообщениями (статус «Готово» + просьба оценить)."""
    b, today = n.booking, cfg.now().date()
    if n.kind == "stage":
        st = n.data["stage"]
        msg = texts.stage_msg(cfg, b, st, today)
        if st == "approval":
            return [(msg, kb.approval(b))]
        if st == "ready":
            return [(msg, None), (texts.ask_rating(), kb.rating(b))]
        return [(msg, None)]
    if n.kind == "waitlist":
        return [(texts.waitlist_slot(cfg, n.data["start"], today), kb.waitlist_offer(n.data["start"]))]
    if n.kind == "new_admin":
        return [(texts.admin_new(cfg, b, today), None)]
    if n.kind == "cancel_admin":
        return [(texts.admin_cancel(cfg, b, today, n.data.get("waitlisted", 0)), None)]
    if n.kind == "approval_admin":
        return [(texts.admin_approval(cfg, b, n.data["decision"]), None)]
    if n.kind == "rating_admin":
        return [(texts.admin_rating(b, n.data["stars"]), None)]
    if n.kind == "feedback_admin":
        return [(texts.admin_feedback(b, n.data["text"]), None)]
    raise ValueError(n.kind)


async def deliver(bot: Bot | None, cfg: Config, notices: list[Notice]) -> int:
    if bot is None:
        return 0
    waitlisted = sum(1 for n in notices if n.kind == "waitlist")
    sent = 0
    for n in notices:
        if n.kind == "cancel_admin":
            n.data["waitlisted"] = waitlisted
        targets = list(cfg.admin_ids) if n.to_admins else ([n.user_id] if n.user_id else [])
        for text, markup in render(cfg, n):
            for chat in targets:
                sent += await safe_send(bot, chat, text, markup)
    return sent


async def forward_media(bot: Bot, cfg: Config, media: list[dict], caption: str) -> None:
    """Фото/видео/голосовые клиента - мастерам, чтобы посмотреть до приезда машины."""
    send = {"photo": bot.send_photo, "video": bot.send_video, "voice": bot.send_voice}
    for admin in cfg.admin_ids:
        for i, m in enumerate(media[:5]):
            try:
                await send[m["type"]](admin, m["file_id"], caption=caption if i == 0 else None)
            except (TelegramAPIError, KeyError) as exc:
                log.warning("media to %s failed: %s", admin, exc)
