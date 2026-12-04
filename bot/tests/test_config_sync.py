"""public/data/config.json - копия bot/config.json: сайт, эмулятор и бот считают по одним данным."""
import json

from .conftest import BOT

PUBLIC = BOT.parent / "public" / "data" / "config.json"


def test_public_copy_matches(raw):
    assert PUBLIC.exists(), "запустите: python -m avto_bot.sync_config"
    assert json.loads(PUBLIC.read_text(encoding="utf-8")) == raw


def test_config_is_consistent(raw):
    ids = [s["id"] for s in raw["symptoms"]]
    assert ids[:6] == ["nostart", "check", "battery", "light", "window", "heater"] and "other" in ids
    assert all(s["duration"] > 0 and s["price_from"] > 0 for s in raw["symptoms"])
    assert 1 <= len(raw["bays"]) <= 2
    assert [s["id"] for s in raw["statuses"]] == ["accepted", "diag", "approval", "in_work", "parts", "ready"]
    assert "примерн" in raw["price_note"].lower() and "ПРИМЕРНЫЕ" in raw["_comment"]
    assert raw["reviews"]["google"].startswith("https://")
    assert any("футболят" in ex["text"] for ex in raw["review_examples"])
    for ex in raw["review_examples"]:
        assert len(ex["replies"]) == 2 and not any("—" in r for r in ex["replies"])


def test_dry_check_without_tokens(monkeypatch, tmp_path):
    from avto_bot import main
    monkeypatch.setenv("DB_PATH", str(tmp_path / "x.db"))
    assert main.check() == 0
