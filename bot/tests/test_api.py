import pytest
from fastapi.testclient import TestClient

from avto_bot.api import create_app
from avto_bot.seed import seed


@pytest.fixture
def api(cfg, repo):
    return TestClient(create_app(cfg, repo))


def body(**kw):
    d = {"symptom": "nostart", "date": "2026-12-07", "time": "15:00", "name": "Андрей", "phone": "+375291234567",
         "car": "Skoda Octavia 2014", "note": "не заводится"}
    d.update(kw)
    return d


def test_health_and_config(api, raw):
    assert api.get("/api/health").json()["ok"]
    assert api.get("/api/config").json() == raw


def test_days_slots_and_waitlist_flag(api, repo):
    r = api.get("/api/days", params={"symptom": "nostart"}).json()
    assert r["first"] == "2026-12-07T14:00" and r["waitlist"] is False
    assert api.get("/api/slots", params={"symptom": "nostart", "date": "2026-12-07"}).json()["slots"][0] == {"time": "14:00", "bay": "b1"}
    seed(repo)
    r = api.get("/api/days", params={"symptom": "nostart"}).json()
    assert r["first"] == "2026-12-09T09:00" and r["waitlist"] is True
    assert api.get("/api/days", params={"symptom": "nope"}).status_code == 404


def test_book_until_bays_full_and_status(api):
    r1 = api.post("/api/bookings", json=body())
    assert r1.status_code == 201 and r1.json()["bay"] == "b1"
    assert api.post("/api/bookings", json=body(name="Ольга")).json()["bay"] == "b2"
    assert api.post("/api/bookings", json=body(name="Игорь")).status_code == 409
    code = r1.json()["code"]
    st = api.get(f"/api/bookings/{code}").json()
    assert st["stage"] is None and st["start"].endswith("15:00")
    assert api.post(f"/api/bookings/{code}/cancel").json()["ok"]
    assert api.get("/api/bookings/XXXXX").status_code == 404


def test_validation_and_lead_time(api):
    assert api.post("/api/bookings", json=body(time="3pm")).status_code == 422
    assert api.post("/api/bookings", json=body(time="13:00")).status_code == 409  # меньше 2 часов до начала
