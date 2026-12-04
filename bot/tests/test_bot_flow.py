"""Сценарии бота через dispatcher с фейковой сессией: ни одного запроса в Telegram."""
import datetime as dt

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import EditMessageText, SendMessage, SendPhoto, SendVideo, TelegramMethod
from aiogram.types import CallbackQuery, Chat, Contact, Message, Update, User

from avto_bot import ops
from avto_bot.main import build_dispatcher

from .conftest import ADMIN, CLIENT, OTHER, at

REAL = "Приезжаешь повторно - футболят, говорят приезжать через неделю."


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def close(self):
        pass

    async def stream_content(self, *a, **kw):  # pragma: no cover
        yield b""

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, (SendMessage, SendPhoto, SendVideo, EditMessageText)):
            return Message(message_id=len(self.calls), date=dt.datetime.now(),
                           chat=Chat(id=getattr(method, "chat_id", 0) or 0, type="private"),
                           text=getattr(method, "text", None) or getattr(method, "caption", None))
        return True

    def sent(self, chat_id):
        return [m for m in self.calls if isinstance(m, (SendMessage, EditMessageText)) and m.chat_id == chat_id]

    def texts(self, chat_id):
        return [m.text for m in self.sent(chat_id)]

    def buttons(self, chat_id):
        out = []
        for m in self.sent(chat_id):
            rm = m.reply_markup
            if rm is not None and hasattr(rm, "inline_keyboard"):
                out += [b.callback_data or b.url for row in rm.inline_keyboard for b in row]
        return out


@pytest.fixture
def env(cfg, repo):
    dp = build_dispatcher(cfg, repo)
    s = FakeSession()
    bot = Bot("123456:" + "A" * 35, session=s)
    return dp, bot, s


def _user(uid):
    return User(id=uid, is_bot=False, first_name=f"U{uid}")


def msg(uid, text=None, contact=None):
    return Update(update_id=1, message=Message(message_id=1, date=dt.datetime.now(), chat=Chat(id=uid, type="private"),
                                               from_user=_user(uid), text=text, contact=contact))


def cb(uid, data):
    m = Message(message_id=5, date=dt.datetime.now(), chat=Chat(id=uid, type="private"), text="x")
    return Update(update_id=2, callback_query=CallbackQuery(id="c", from_user=_user(uid), chat_instance="i", data=data, message=m))


def video(uid, caption=None):
    from aiogram.types import Video
    return Update(update_id=3, message=Message(message_id=2, date=dt.datetime.now(), chat=Chat(id=uid, type="private"),
                                               from_user=_user(uid), caption=caption,
                                               video=Video(file_id="V1", file_unique_id="v1", width=10, height=10, duration=5)))


async def _book(dp, bot, slot="202612071500"):
    for u in [msg(CLIENT, "/start"), cb(CLIENT, "book"), cb(CLIENT, "sym:nostart"), msg(CLIENT, "Skoda Octavia 2014"),
              video(CLIENT, "стартер крутит, не схватывает"), cb(CLIENT, "media:done"), cb(CLIENT, "day:20261207"),
              cb(CLIENT, "slot:" + slot), cb(CLIENT, "bk:ok"),
              msg(CLIENT, contact=Contact(phone_number="+375291112233", first_name="A", user_id=CLIENT))]:
        await dp.feed_update(bot, u)


async def test_booking_with_video_notifies_master(env, repo):
    dp, bot, s = env
    await _book(dp, bot)
    t = "\n".join(s.texts(CLIENT))
    assert "Ближайшее окно: <b>сегодня в 14:00</b>" in t and "Лист ожидания" not in t
    assert "Ждём вас <b>сегодня в 15:00</b>" in t and "Ваупшасова 3Г" in t and "🧭" in t
    admin = "\n".join(s.texts(ADMIN))
    assert "Запись из бота" in admin and "Не заводится" in admin and "📎 1" in admin and "стартер крутит" in admin
    sv = [m for m in s.calls if isinstance(m, SendVideo)]
    assert sv and sv[0].chat_id == ADMIN and sv[0].video == "V1"
    b = repo.day(at(15).date())[0]
    assert b.phone == "+375291112233" and b.media == [{"type": "video", "file_id": "V1"}] and b.user_id == CLIENT


async def test_far_window_offers_waitlist_and_cancel_notifies(env, repo):
    from avto_bot.seed import seed
    dp, bot, s = env
    seed(repo)
    for u in [cb(OTHER, "book"), cb(OTHER, "sym:battery"), msg(OTHER, "Kia Rio 2018"), cb(OTHER, "media:done")]:
        await dp.feed_update(bot, u)
    assert any("Лист ожидания" in t for t in s.texts(OTHER)) and "wl" in s.buttons(OTHER)
    await dp.feed_update(bot, cb(OTHER, "wl"))
    assert any("листе ожидания" in t for t in s.texts(OTHER))
    # мастер записал кого-то, тот отменил -> окно уходит в лист ожидания
    first = repo.day(at(9).date())[0]
    first.user_id = CLIENT
    repo.save(first)
    await dp.feed_update(bot, cb(CLIENT, f"cx:{first.id}"))
    assert any("Освободилось окно" in t and "09:00" in t for t in s.texts(OTHER))
    await dp.feed_update(bot, cb(OTHER, "wlt:202612070900"))
    mine = repo.of_user(OTHER)
    assert mine and mine[0].start == at(9) and mine[0].symptom_id == "battery" and mine[0].car == "Kia Rio 2018"
    assert any("Лист ожидания: предложили" in t for t in s.texts(ADMIN))


async def test_status_approval_ready_and_google_review(env, repo):
    dp, bot, s = env
    me, _ = ops.book(repo, "nostart", at(15), user_id=CLIENT, name="A", car="Skoda", phone="+375291112233")
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:accepted"))
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:diag"))
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:approval"))
    await dp.feed_update(bot, msg(ADMIN, "Датчик коленвала, 95"))
    t = "\n".join(s.texts(CLIENT))
    assert "Принята" in t and "Диагностика" in t and "Датчик коленвала" in t and "~95 BYN" in t
    assert f"ap:{me.id}:approved" in s.buttons(CLIENT) and f"ap:{me.id}:call" in s.buttons(CLIENT)
    await dp.feed_update(bot, cb(CLIENT, f"ap:{me.id}:approved"))
    assert any("согласен" in t and "95 BYN" in t for t in s.texts(ADMIN))
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:in_work"))
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:parts"))
    await dp.feed_update(bot, cb(ADMIN, f"pt:{me.id}:2"))
    assert any("Ждём запчасть" in t and "ср, 9 декабря" in t for t in s.texts(CLIENT))
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:ready"))
    assert any("Готово" in t for t in s.texts(CLIENT)) and f"rt:{me.id}:5" in s.buttons(CLIENT)
    await dp.feed_update(bot, cb(CLIENT, f"rt:{me.id}:5"))
    assert any(u and u.startswith("https://www.google.com/maps") for u in s.buttons(CLIENT))
    assert repo.get(me.id).rating == 5 and repo.feedback() == []
    # клиент не может менять статус
    n = len(s.calls)
    await dp.feed_update(bot, cb(CLIENT, f"st:{me.id}:accepted"))
    assert repo.get(me.id).stage == "ready" and not [m for m in s.calls[n:] if isinstance(m, SendMessage)]


async def test_call_me_and_low_rating_private(env, repo):
    dp, bot, s = env
    me, _ = ops.book(repo, "light", at(15), user_id=CLIENT, name="A", car="Kia", phone="+375291112233")
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:approval"))
    await dp.feed_update(bot, cb(ADMIN, f"fx:{me.id}"))
    await dp.feed_update(bot, cb(CLIENT, f"ap:{me.id}:call"))
    assert any("ждём звонка" in t for t in s.texts(CLIENT))
    assert any("позвонит по ремонту" in t for t in s.texts(ADMIN))
    await dp.feed_update(bot, cb(ADMIN, f"st:{me.id}:ready"))
    await dp.feed_update(bot, cb(CLIENT, f"rt:{me.id}:2"))
    await dp.feed_update(bot, msg(CLIENT, "долго не могли дозвониться"))
    admin = "\n".join(s.texts(ADMIN))
    assert "Оценка 2★" in admin and "в Google не ушла" in admin and "долго не могли дозвониться" in admin
    assert not any((u or "").startswith("https://www.google.com") for u in s.buttons(CLIENT))


async def test_admin_board_and_review_helper(env, repo):
    dp, bot, s = env
    ops.book(repo, "nostart", at(15), user_id=CLIENT, name="A", car="Skoda Octavia")
    await dp.feed_update(bot, msg(ADMIN, "/today"))
    board = s.texts(ADMIN)[-1]
    assert "Бокс 1" in board and "15:00-16:00 Skoda Octavia" in board
    await dp.feed_update(bot, msg(CLIENT, "/today"))
    assert not s.texts(CLIENT)
    await dp.feed_update(bot, msg(ADMIN, "/review"))
    assert "rv:neg" in s.buttons(ADMIN)
    await dp.feed_update(bot, cb(ADMIN, "rv:neg"))
    t = s.texts(ADMIN)
    assert any("футболят" in x for x in t) and len([x for x in t if "(пример)" in x]) == 2
    await dp.feed_update(bot, msg(ADMIN, "/review"))
    await dp.feed_update(bot, msg(ADMIN, REAL))
    variants = [x for x in s.texts(ADMIN) if x.startswith("<b>Вариант") and "шаблон" in x]
    assert len(variants) == 2


async def test_demo_admin_toggle(env, cfg):
    dp, bot, s = env
    await dp.feed_update(bot, msg(OTHER, "/demo_admin"))
    assert cfg.is_admin(OTHER)
    await dp.feed_update(bot, msg(OTHER, "/demo_admin"))
    assert not cfg.is_admin(OTHER)


async def test_demo_flow_runs_to_ready(env, repo, monkeypatch):
    import asyncio

    from avto_bot.handlers import demo
    monkeypatch.setattr(demo, "STEP_PAUSE", 0)
    dp, bot, s = env
    await dp.feed_update(bot, msg(CLIENT, "/demo_flow"))
    t = "\n".join(s.texts(CLIENT))
    assert "Принята" in t and "Диагностика" in t and "Нужно согласовать" in t
    bid = repo.of_user(CLIENT)[0].id
    await dp.feed_update(bot, cb(CLIENT, f"ap:{bid}:approved"))
    for _ in range(20):
        await asyncio.sleep(0)
    t = "\n".join(s.texts(CLIENT))
    assert "В работе" in t and "Готово" in t and repo.get(bid).status == "done"
    await dp.feed_update(bot, msg(CLIENT, "/demo_reset"))
    assert any("Сбросил" in x for x in s.texts(CLIENT))
