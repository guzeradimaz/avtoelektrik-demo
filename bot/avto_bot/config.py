"""Загрузка config.json (данные СТО) и переменных окружения (.env)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

BOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = BOT_DIR / "config.json"


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        return
    load_dotenv(BOT_DIR / ".env")


def hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


@dataclass
class Symptom:
    id: str
    name: str
    short: str
    emoji: str
    duration: int  # минут на диагностику
    price_from: int

    @property
    def price_text(self) -> str:
        return f"от {self.price_from} BYN"

    @property
    def label(self) -> str:
        return f"{self.emoji} {self.short}"


@dataclass
class Bay:
    id: str
    name: str
    open: time
    close: time
    days_off: list[int] = field(default_factory=list)  # 0 = пн

    def hours(self, day: date) -> tuple[datetime, datetime] | None:
        if day.weekday() in self.days_off:
            return None
        return datetime.combine(day, self.open), datetime.combine(day, self.close)


@dataclass
class Config:
    raw: dict
    symptoms: dict[str, Symptom]
    bays: list[Bay]
    tz: ZoneInfo
    token: str = ""
    admin_ids: set[int] = field(default_factory=set)
    demo_mode: bool = True
    db_path: str = str(BOT_DIR / "data" / "avtoelektrik.db")
    http_host: str = "127.0.0.1"
    http_port: int = 8831
    anthropic_key: str = ""

    @property
    def business(self) -> dict:
        return self.raw["business"]

    @property
    def step(self) -> int:
        return int(self.raw["slot_step_min"])

    @property
    def min_lead(self) -> int:
        return int(self.raw["min_lead_min"])

    @property
    def booking_days(self) -> int:
        return int(self.raw["booking_days"])

    @property
    def waitlist_after_days(self) -> int:
        return int(self.raw.get("waitlist_after_days", 2))

    @property
    def statuses(self) -> list[dict]:
        return self.raw["statuses"]

    @property
    def stage_ids(self) -> list[str]:
        return [s["id"] for s in self.statuses]

    def stage(self, sid: str) -> dict:
        return next(s for s in self.statuses if s["id"] == sid)

    @property
    def google_review_url(self) -> str:
        return self.raw["reviews"]["google"]

    @property
    def review_examples(self) -> list[dict]:
        return self.raw.get("review_examples", [])

    @property
    def review_model(self) -> str:
        return os.getenv("REVIEW_MODEL") or self.raw.get("review_ai", {}).get("model", "claude-sonnet-5")

    @property
    def review_max_tokens(self) -> int:
        return int(self.raw.get("review_ai", {}).get("max_tokens", 1500))

    def now(self) -> datetime:
        """Текущее местное время без tzinfo (все даты в БД - местные)."""
        return datetime.now(self.tz).replace(tzinfo=None, second=0, microsecond=0)

    def bay(self, bay_id: str) -> Bay:
        return next(b for b in self.bays if b.id == bay_id)

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.admin_ids


def parse_config(raw: dict, **env) -> Config:
    symptoms = {
        s["id"]: Symptom(id=s["id"], name=s["name"], short=s.get("short", s["name"]), emoji=s.get("emoji", "•"),
                         duration=int(s["duration"]), price_from=int(s["price_from"]))
        for s in raw["symptoms"]
    }
    bays = [Bay(id=b["id"], name=b["name"], open=hm(b["open"]), close=hm(b["close"]),
                days_off=list(b.get("days_off", []))) for b in raw["bays"]]
    return Config(raw=raw, symptoms=symptoms, bays=bays, tz=ZoneInfo(raw.get("timezone", "Europe/Minsk")), **env)


def load_config(path: str | Path | None = None) -> Config:
    _load_dotenv()
    path = Path(path or os.getenv("CONFIG_PATH") or DEFAULT_CONFIG)
    raw = json.loads(path.read_text(encoding="utf-8"))
    admins = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
    env = dict(
        token=os.getenv("BOT_TOKEN", ""),
        admin_ids=admins,
        demo_mode=os.getenv("DEMO_MODE", "1") == "1",
        anthropic_key=os.getenv("ANTHROPIC_API_KEY", ""),
        http_host=os.getenv("HTTP_HOST", "127.0.0.1"),
        http_port=int(os.getenv("HTTP_PORT", "8831")),
    )
    if os.getenv("DB_PATH"):
        env["db_path"] = os.environ["DB_PATH"]
    return parse_config(raw, **env)
