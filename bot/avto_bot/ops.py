"""Операции над записями: БД + расписание. Возвращают уведомления (Notice), которые рендерит
notifier.py. Используются и ботом, и HTTP API."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from . import schedule as sch
from .db import Repo
from .schedule import Booking


class SlotBusy(Exception):
    pass


@dataclass
class Notice:
    kind: str  # new_admin | cancel_admin | stage | approval_admin | waitlist | rating_admin | feedback_admin
    booking: Booking | None
    to_admins: bool = False
    data: dict = field(default_factory=dict)
    user_id_override: int | None = None

    @property
    def user_id(self) -> int | None:
        if self.to_admins:
            return None
        return self.user_id_override or (self.booking.user_id if self.booking else None)


def book(repo: Repo, symptom_id: str, start: datetime, *, user_id: int | None, name: str, car: str,
         phone: str = "", note: str = "", media: list[dict] | None = None, source: str = "tg") -> tuple[Booking, list[Notice]]:
    cfg = repo.cfg
    if symptom_id not in cfg.symptoms:
        raise ValueError("unknown symptom")
    bay = sch.pick_bay(cfg, repo.day(start.date()), symptom_id, start)
    if not bay:
        raise SlotBusy()
    b = repo.add(Booking(id=0, bay_id=bay, symptom_id=symptom_id, start=start,
                         duration=cfg.symptoms[symptom_id].duration, user_id=user_id, name=name, car=car,
                         phone=phone, note=note, media=list(media or []), source=source))
    if user_id:
        repo.close_wait(user_id)
    return b, [Notice("new_admin", b, to_admins=True)]


def cancel(repo: Repo, bid: int) -> list[Notice]:
    """Отмена: окно освободилось - пишем всем из листа ожидания с подходящей диагностикой."""
    b = repo.get(bid)
    b.status = "cancelled"
    repo.save(b)
    notes = [Notice("cancel_admin", b, to_admins=True)]
    for w in repo.waiting():
        if w["user_id"] == b.user_id:
            continue
        sym = w["symptom_id"] if w["symptom_id"] in repo.cfg.symptoms else "other"
        if sch.pick_bay(repo.cfg, repo.day(b.start.date()), sym, b.start):
            notes.append(Notice("waitlist", None, user_id_override=w["user_id"],
                                data={"start": b.start, "symptom": sym, "car": w["car"]}))
    return notes


def join_waitlist(repo: Repo, user_id: int, symptom_id: str, car: str) -> int:
    return repo.add_wait(user_id, symptom_id, car)


# ---------- статус ремонта ----------
def set_stage(repo: Repo, bid: int, stage: str, *, fault: str | None = None, price: int | None = None,
              parts_date: date | None = None) -> list[Notice]:
    cfg = repo.cfg
    if stage not in cfg.stage_ids:
        raise ValueError("unknown stage")
    b = repo.get(bid)
    b.stage = stage
    if stage == "approval":
        df = cfg.raw.get("demo_fault", {})
        b.fault = fault or b.fault or df.get("name", "")
        b.price = price if price is not None else (b.price or df.get("price"))
        b.approval = "pending"
    if stage == "parts":
        b.parts_date = parts_date.isoformat() if parts_date else b.parts_date
    b.status = "done" if stage == "ready" else "in_work"
    repo.save(b)
    return [Notice("stage", b, data={"stage": stage})]


def decide(repo: Repo, bid: int, decision: str) -> list[Notice]:
    """Клиент ответил на «Нужно согласовать»: approved -> сразу «В работе», call -> мастер ждёт звонка."""
    if decision not in ("approved", "call"):
        raise ValueError("bad decision")
    b = repo.get(bid)
    b.approval = decision
    repo.save(b)
    return [Notice("approval_admin", b, to_admins=True, data={"decision": decision})]


def rate(repo: Repo, bid: int, stars: int) -> list[Notice]:
    """Оценка после «Готово». 5 - клиенту ссылка на Google; 1-4 - только владельцу, публично не уходит."""
    if not 1 <= stars <= 5:
        raise ValueError("bad rating")
    b = repo.get(bid)
    b.rating = stars
    repo.save(b)
    if stars == 5:
        return []
    repo.add_feedback(b.id, b.user_id or 0, stars)
    return [Notice("rating_admin", b, to_admins=True, data={"stars": stars})]


def feedback_text(repo: Repo, bid: int, text: str) -> list[Notice]:
    b = repo.get(bid)
    repo.add_feedback(b.id, b.user_id or 0, b.rating or 0, text)
    return [Notice("feedback_admin", b, to_admins=True, data={"text": text})]
