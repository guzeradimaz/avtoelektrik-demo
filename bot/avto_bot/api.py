"""HTTP API для формы записи на сайте. Работает в одном процессе с ботом.

nginx: location /demo/avtoelektrik/api/ { proxy_pass http://127.0.0.1:8831/api/; }
Если API нет (статический демо-хостинг), форма на сайте сама переключается на мок-данные и localStorage.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import ops
from . import schedule as sch
from .config import Config
from .db import Repo
from .notifier import deliver


class BookIn(BaseModel):
    symptom: str
    date: date
    time: str = Field(pattern=r"^\d{2}:\d{2}$")
    name: str = Field(min_length=1, max_length=60)
    phone: str = Field(min_length=5, max_length=25)
    car: str = Field(min_length=2, max_length=60)
    note: str = Field("", max_length=300)


def _out(cfg: Config, b: sch.Booking) -> dict:
    return {
        "id": b.id, "code": b.code, "symptom": b.symptom_id, "symptom_name": cfg.symptoms[b.symptom_id].name,
        "start": b.start.isoformat(timespec="minutes"), "end": b.end.isoformat(timespec="minutes"),
        "bay": b.bay_id, "bay_name": cfg.bay(b.bay_id).name, "status": b.status, "stage": b.stage,
        "stage_title": cfg.stage(b.stage)["title"] if b.stage else None,
        "fault": b.fault or None, "price": b.price, "approval": b.approval, "parts_date": b.parts_date or None,
        "car": b.car,
    }


def create_app(cfg: Config, repo: Repo, bot=None) -> FastAPI:
    app = FastAPI(title="Avtoelektrik booking API", docs_url=None, redoc_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])

    def _check(symptom: str):
        if symptom not in cfg.symptoms:
            raise HTTPException(404, "unknown symptom")

    @app.get("/api/health")
    def health():
        return {"ok": True, "now": cfg.now().isoformat(timespec="minutes")}

    @app.get("/api/config")
    def config():
        return cfg.raw

    @app.get("/api/days")
    def days(symptom: str):
        _check(symptom)
        now = cfg.now()
        out = []
        for plus in range(cfg.booking_days):
            d = now.date() + timedelta(days=plus)
            out.append({"date": d.isoformat(), "free": len(sch.free_slots(cfg, repo.day(d), symptom, d, now))})
        first = sch.first_free(cfg, repo.day, symptom, now)
        return {"symptom": symptom, "days": out, "first": first.isoformat(timespec="minutes") if first else None,
                "waitlist": sch.is_far(cfg, first, now)}

    @app.get("/api/slots")
    def slots(symptom: str, date: date):
        _check(symptom)
        free = sch.free_slots(cfg, repo.day(date), symptom, date, cfg.now())
        return {"symptom": symptom, "date": date.isoformat(),
                "slots": [{"time": t.strftime("%H:%M"), "bay": p} for t, p in free]}

    @app.post("/api/bookings", status_code=201)
    async def create(body: BookIn):
        _check(body.symptom)
        start = datetime.combine(body.date, datetime.strptime(body.time, "%H:%M").time())
        if start < cfg.now() + timedelta(minutes=cfg.min_lead):
            raise HTTPException(409, "too late for this slot")
        try:
            b, notes = ops.book(repo, body.symptom, start, user_id=None, name=body.name.strip(), car=body.car.strip(),
                                phone=body.phone.strip(), note=body.note.strip(), source="web")
        except ops.SlotBusy:
            raise HTTPException(409, "slot is busy") from None
        await deliver(bot, cfg, notes)
        return _out(cfg, b)

    @app.get("/api/bookings/{code}")
    def status(code: str):
        b = repo.by_code(code)
        if not b:
            raise HTTPException(404, "not found")
        return _out(cfg, b)

    @app.post("/api/bookings/{code}/cancel")
    async def cancel(code: str):
        b = repo.by_code(code)
        if not b or b.status != "booked":
            raise HTTPException(404, "not found")
        await deliver(bot, cfg, ops.cancel(repo, b.id))
        return {"ok": True}

    return app
