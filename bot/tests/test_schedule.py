from datetime import date

from avto_bot import schedule as sch
from avto_bot.schedule import Booking
from avto_bot.seed import seed

from .conftest import NOW, at


def bk(i, bay, h, m=0, dur=60, day=7, status="booked"):
    return Booking(id=i, bay_id=bay, symptom_id="nostart", start=at(h, m, day), duration=dur, status=status)


def test_free_slots_respect_lead_time_and_hours(cfg):
    slots = sch.free_slots(cfg, [], "nostart", NOW.date(), NOW)
    assert slots[0][0] == at(14) and slots[-1][0] == at(17)  # 12:00 + 2 ч, последнее окно до 18:00
    assert sch.free_slots(cfg, [], "battery", NOW.date(), NOW)[-1][0] == at(16)  # 90 мин не влезают в 17:00
    assert sch.free_slots(cfg, [], "nostart", date(2026, 12, 12), NOW) == []  # суббота


def test_two_bays_then_busy(cfg):
    day = [bk(1, "b1", 15)]
    assert sch.pick_bay(cfg, day, "nostart", at(15)) == "b2"
    day.append(bk(2, "b2", 15))
    assert sch.pick_bay(cfg, day, "nostart", at(15)) is None
    assert at(15) not in [t for t, _ in sch.free_slots(cfg, day, "nostart", NOW.date(), NOW)]
    day[0].status = "cancelled"
    assert sch.pick_bay(cfg, day, "nostart", at(15)) == "b1"


def test_first_free_and_waitlist(cfg, repo):
    first = sch.first_free(cfg, repo.day, "nostart", NOW)
    assert first == at(14) and not sch.is_far(cfg, first, NOW)
    seed(repo)  # сегодня и завтра заняты полностью
    first = sch.first_free(cfg, repo.day, "nostart", NOW)
    assert first == at(9, day=9) and sch.is_far(cfg, first, NOW)
    assert sch.is_far(cfg, None, NOW)


def test_day_load(cfg):
    load = sch.day_load(cfg, [bk(1, "b1", 9, dur=270)], NOW.date())
    assert load == {"b1": 50, "b2": 0}
