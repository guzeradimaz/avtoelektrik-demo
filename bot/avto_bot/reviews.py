"""Помощник ответов на отзывы: мастер вставляет текст отзыва - бот предлагает 2 вежливых ответа
от имени СТО. Без выдуманных фактов: не обещаем того, чего нет, не спорим с клиентом.

Режимы:
  * ANTHROPIC_API_KEY задан -> Claude через официальный SDK `anthropic` (модель из config.json);
  * иначе (или при любой ошибке API) -> шаблоны по ключевым словам;
  * встроенные примеры из config.json (review_examples) - с заранее написанными ответами, без API.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from .config import Config

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """Ты помогаешь владельцу СТО (автоэлектрика) ответить на отзыв клиента в Google Картах.
Пиши по-русски, от имени сервиса («мы»), вежливо и коротко: 2-4 предложения.

Правила:
- Не выдумывай факты: никаких причин, имён, дат, скидок, «уже исправили», которых нет в отзыве или в данных ниже.
- Не спорь с клиентом и не перекладывай вину.
- Если клиент недоволен - извинись за конкретное неудобство из отзыва.
- Пригласи связаться: телефон сервиса из данных ниже.
- Онлайн-запись упоминай только как предложение («если удобно, можно записаться онлайн»), а не как решённую проблему.
- Без длинных тире, только обычный дефис. Без эмодзи.

Верни ровно JSON без пояснений: {"variants": ["вариант 1", "вариант 2"]}.
Вариант 1 - сдержанный и короткий. Вариант 2 - теплее и чуть подробнее."""


@dataclass
class Suggestion:
    mode: str  # "ai" | "template" | "example"
    variants: list[str]


# ---------- шаблоны ----------
TOPICS = [
    ("refused", r"футбол|через неделю|не принял|не взял|отказал|отправил|приезжай(те)? позже|повторно"),
    ("wait", r"жд|прожд|очеред|долго|опозд|не дозвон"),
    ("price", r"дорог|цен|переплат|счёт|счет|навязал"),
    ("quality", r"не почини|сломал|опять|снова|плохо сделал|некачеств|не нашли"),
    ("rude", r"хам|груб|нахам|не отвеча|игнор"),
]


def detect_topic(text: str) -> str:
    t = text.lower()
    return next((key for key, pat in TOPICS if re.search(pat, t)), "other")


def _positive(text: str) -> bool:
    t = text.lower()
    return bool(re.search(r"спасиб|рекоменд|отличн|быстро|нашли|молодц|супер|помогли", t)) and not re.search(
        r"не рекоменд|ужас|футбол|никогда|не нашли|не помогли", t)


def template_replies(text: str, cfg: Config) -> list[str]:
    phone = cfg.business["phone"]
    if _positive(text):
        return [
            "Спасибо за отзыв! Рады, что смогли помочь. Хороших дорог.",
            f"Спасибо, что нашли время написать! Если что-то понадобится, звоните или пишите: {phone}.",
        ]
    key = detect_topic(text)
    if key == "refused":
        return [
            f"Извините, что при повторном обращении вас не приняли - так быть не должно. "
            f"Позвоните нам, пожалуйста: {phone}, подберём время.",
            f"Спасибо, что написали прямо. Нам жаль, что пришлось ехать впустую. Позвоните или напишите: {phone} - "
            "разберёмся, а если удобно, можно записаться онлайн на конкретное время.",
        ]
    upset = {"wait": "долгое ожидание", "price": "вопрос с ценой", "quality": "результат ремонта",
             "rude": "общение с нами"}.get(key, "визит к нам")
    return [
        f"Извините за {upset}. Позвоните нам, пожалуйста: {phone} - хотим разобраться.",
        f"Спасибо, что написали. Нам жаль, что {upset} вас расстроил(о). Расскажите подробности по телефону {phone}, "
        "постараемся всё решить.",
    ]


def example(cfg: Config, ex_id: str) -> dict | None:
    return next((x for x in cfg.review_examples if x["id"] == ex_id), None)


# ---------- Claude ----------
def _parse_variants(raw: str) -> list[str]:
    m = re.search(r"\{.*\}", raw, re.S)
    data = json.loads(m.group(0) if m else raw)
    vs = [str(v).strip().replace("—", "-").replace("–", "-") for v in data["variants"] if str(v).strip()]
    if len(vs) < 2:
        raise ValueError("expected 2 variants")
    return vs[:2]


def make_client(cfg: Config):
    """AsyncAnthropic-клиент или None, если ключа нет."""
    if not cfg.anthropic_key:
        return None
    from anthropic import AsyncAnthropic

    return AsyncAnthropic(api_key=cfg.anthropic_key)


async def ai_replies(text: str, cfg: Config, client) -> list[str]:
    b = cfg.business
    facts = (f"Данные сервиса: {b['full_name']}, {b['city']}, {b['address']}. "
             f"Телефон: {b['phone']} ({b['messengers']}).")
    resp = await client.messages.create(
        model=cfg.review_model,
        max_tokens=cfg.review_max_tokens,
        system=SYSTEM_PROMPT + "\n\n" + facts,
        messages=[{"role": "user", "content": f"Отзыв клиента:\n<review>\n{text.strip()}\n</review>"}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("refusal")
    out = "".join(getattr(blk, "text", "") for blk in resp.content if getattr(blk, "type", "") == "text")
    return _parse_variants(out)


async def suggest(text: str, cfg: Config, client=None) -> Suggestion:
    text = (text or "").strip()
    if client is not None:
        try:
            return Suggestion("ai", await ai_replies(text, cfg, client))
        except Exception:  # noqa: BLE001 - любая ошибка API -> шаблоны, мастер не должен остаться без ответа
            log.exception("review AI failed, falling back to templates")
    return Suggestion("template", template_replies(text, cfg))
