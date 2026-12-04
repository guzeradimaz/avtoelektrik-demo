from datetime import timedelta

import pytest

from avto_bot import ops

from .conftest import CLIENT, OTHER, NOW, at


def test_book_and_busy(repo):
    b, notes = ops.book(repo, "nostart", at(15), user_id=CLIENT, name="A", car="VW", note="стартер крутит",
                        media=[{"type": "video", "file_id": "V1"}])
    assert b.bay_id == "b1" and b.duration == 60 and notes[0].kind == "new_admin"
    assert repo.get(b.id).media == [{"type": "video", "file_id": "V1"}]
    ops.book(repo, "check", at(15), user_id=None, name="B", car="Kia")
    with pytest.raises(ops.SlotBusy):
        ops.book(repo, "nostart", at(15), user_id=None, name="C", car="X")


def test_cancel_offers_slot_to_waitlist(repo):
    ops.join_waitlist(repo, OTHER, "battery", "Kia Rio")
    b, _ = ops.book(repo, "nostart", at(14), user_id=CLIENT, name="A", car="VW")
    notes = ops.cancel(repo, b.id)
    wl = [n for n in notes if n.kind == "waitlist"]
    assert wl and wl[0].user_id == OTHER and wl[0].data["start"] == at(14)
    ops.book(repo, "battery", at(14), user_id=OTHER, name="B", car="Kia")
    assert repo.waiting() == []  # записался - из листа ожидания убран


def test_stages_approval_parts_ready_and_rating(repo):
    b, _ = ops.book(repo, "nostart", at(15), user_id=CLIENT, name="A", car="VW")
    ops.set_stage(repo, b.id, "accepted")
    assert repo.get(b.id).status == "in_work"
    ops.set_stage(repo, b.id, "approval", fault="Датчик коленвала", price=95)
    x = repo.get(b.id)
    assert (x.fault, x.price, x.approval) == ("Датчик коленвала", 95, "pending")
    assert ops.decide(repo, b.id, "approved")[0].to_admins
    ops.set_stage(repo, b.id, "parts", parts_date=NOW.date() + timedelta(days=2))
    assert repo.get(b.id).parts_date == "2026-12-09"
    ops.set_stage(repo, b.id, "ready")
    assert repo.get(b.id).status == "done"
    assert ops.rate(repo, b.id, 5) == []  # 5 -> ссылка на Google, владельцу не пишем
    assert repo.feedback() == []


def test_low_rating_goes_to_owner_only(repo):
    b, _ = ops.book(repo, "nostart", at(15), user_id=CLIENT, name="A", car="VW")
    notes = ops.rate(repo, b.id, 3)
    assert notes[0].kind == "rating_admin" and notes[0].to_admins
    ops.feedback_text(repo, b.id, "долго ждал")
    assert [f["text"] for f in repo.feedback()] == ["", "долго ждал"]
    with pytest.raises(ValueError):
        ops.rate(repo, b.id, 7)


def test_approval_uses_demo_fault_by_default(repo, raw):
    b, _ = ops.book(repo, "nostart", at(15), user_id=CLIENT, name="A", car="VW")
    ops.set_stage(repo, b.id, "approval")
    assert repo.get(b.id).price == raw["demo_fault"]["price"]
