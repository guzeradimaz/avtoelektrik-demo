from types import SimpleNamespace

from avto_bot import reviews

REAL = "Приезжаешь повторно - футболят, говорят приезжать через неделю."
FORBIDDEN = ["скидк", "уже исправил", "новый администратор", "больше не повторится", "—"]


def _check(v, cfg):
    assert len(v) == 2 and v[0] != v[1]
    for text in v:
        assert cfg.business["phone"] in text
        for bad in FORBIDDEN:
            assert bad not in text.lower()


def test_template_for_real_review_is_about_refusal(cfg):
    assert reviews.detect_topic(REAL) == "refused"
    v = reviews.template_replies(REAL, cfg)
    _check(v, cfg)
    assert "не приняли" in v[0]
    assert "онлайн" not in v[0] and "если удобно, можно записаться онлайн" in v[1]


def test_builtin_examples(cfg):
    neg, pos = reviews.example(cfg, "neg"), reviews.example(cfg, "pos")
    assert "футболят" in neg["text"] and "датчик" in pos["text"]
    _check(neg["replies"], cfg)
    assert len(pos["replies"]) == 2 and all("—" not in r for r in pos["replies"])
    assert reviews.example(cfg, "nope") is None


def test_template_topics(cfg):
    for text, key in [("очень дорого, навязали работы", "price"), ("после ремонта опять не заводится, не починили", "quality"),
                      ("мастер нахамил", "rude"), ("ну такое", "other"), ("долго ждал", "wait")]:
        assert reviews.detect_topic(text) == key
        _check(reviews.template_replies(text, cfg), cfg)


def test_positive_review(cfg):
    v = reviews.template_replies("Машина не заводилась - быстро нашли датчик, спасибо!", cfg)
    assert v[0].startswith("Спасибо")


async def test_no_key_no_client(cfg):
    assert reviews.make_client(cfg) is None
    s = await reviews.suggest(REAL, cfg, None)
    assert s.mode == "template"


class FakeMessages:
    def __init__(self, text=None, exc=None, stop="end_turn"):
        self.text, self.exc, self.stop, self.calls = text, exc, stop, []

    async def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return SimpleNamespace(stop_reason=self.stop, content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=self.text),
        ])


def fake_client(**kw):
    return SimpleNamespace(messages=FakeMessages(**kw))


async def test_ai_mode_uses_sdk_shape_and_parses_json(cfg):
    c = fake_client(text='{"variants": ["Простите за ожидание — позвоните нам.", "Нам жаль. Позвоните: +375 29 376-50-30."]}')
    s = await reviews.suggest(REAL, cfg, c)
    assert s.mode == "ai" and len(s.variants) == 2
    assert "—" not in s.variants[0]  # длинные тире заменяются на дефис
    call = c.messages.calls[0]
    assert call["model"] == "claude-sonnet-5"
    assert "Не выдумывай факты" in call["system"] and cfg.business["phone"] in call["system"]
    assert REAL in call["messages"][0]["content"]


async def test_ai_failure_falls_back_to_templates(cfg):
    s = await reviews.suggest(REAL, cfg, fake_client(exc=RuntimeError("network")))
    assert s.mode == "template" and len(s.variants) == 2


async def test_ai_bad_json_or_refusal_falls_back(cfg):
    assert (await reviews.suggest(REAL, cfg, fake_client(text="не JSON"))).mode == "template"
    assert (await reviews.suggest(REAL, cfg, fake_client(text='{"variants":["a","b"]}', stop="refusal"))).mode == "template"


def test_make_client_with_key_builds_async_sdk_client(cfg):
    cfg.anthropic_key = "sk-test-not-real"
    c = reviews.make_client(cfg)  # объект создаётся, запросов не делаем
    from anthropic import AsyncAnthropic
    assert isinstance(c, AsyncAnthropic)
