import re

import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.app.rag.tools import health_advice as health
from mb_02_embedding.app.rag.types import HistoryTurn

CONDITIONS = ["dyslipidemia", "gout", "hypertension", "overweight", "type2_diabetes"]


@pytest.fixture(autouse=True)
def allow_draft(monkeypatch):
    monkeypatch.setenv("HEALTH_ADVICE_ALLOW_DRAFT", "true")


async def ask(question, history=()):
    request = health.health_request(question, history)
    return await health.health_answer(FileProductClient("data/products/food.json"), request)


def said(*questions):
    return [t for q in questions for t in (HistoryTurn("user", q), HistoryTurn("assistant", "..."))]


@pytest.mark.parametrize("condition", CONDITIONS)
def test_every_rule_runs_on_every_dish(condition):
    levels = {health.evaluate(i, condition)[0] for i in health._knowledge().values()}
    assert levels <= set(health.LEVELS)


@pytest.mark.parametrize(
    ("question", "condition"),
    [
        ("tôi bị mỡ máu nên ăn gì", "dyslipidemia"),
        ("toi bi tieu duong type 2 an gi", "type2_diabetes"),
        ("người cao huyết áp ăn gì", "hypertension"),
        ("bị gút thì ăn món nào", "gout"),
        ("tôi thừa cân, gợi ý món", "overweight"),
    ],
)
async def test_recommends_only_dishes_the_rules_accept(question, condition):
    answer = await ask(question)
    names = re.findall(r"^\d\. \*\*(.+?)\*\*", answer, re.M)
    assert names and "bản nháp" in answer
    dishes = list(health._knowledge().values())
    by_name = {i["ten"]: i for i in dishes}
    level = "han_che" if "ăn hạn chế:" in answer else "phu_hop"
    for name in names:
        # Một món gốc lấy mức chặt nhất trong mọi khẩu phần.
        group = [i for i in dishes if i["mon_goc"] == by_name[name]["mon_goc"]]
        levels = [health.evaluate(i, condition)[0] for i in group]
        assert min(levels, key=health.LEVELS.index) == level


async def test_sweets_to_avoid_are_named_not_recommended():
    answer = await ask("tôi bị tiểu đường típ 2, có đồ ngọt không")
    assert "**" not in answer and "nên tránh" in answer


async def test_draft_rules_are_off_by_default(monkeypatch):
    monkeypatch.setenv("HEALTH_ADVICE_ALLOW_DRAFT", "false")
    answer = await ask("tôi bị tiểu đường ăn gì")
    assert "chờ chuyên gia duyệt" in answer and "**" not in answer


@pytest.mark.parametrize(
    "question",
    ["tôi bị suy thận nên ăn gì", "tôi bị tiểu đường và đang mang thai, ăn gì",
     "con tôi bị béo phì ăn gì"],
)
async def test_unsafe_cases_get_no_dishes(question):
    assert "**" not in await ask(question)


@pytest.mark.parametrize(
    ("question", "expected"),
    [("tôi bị đau ngực và khó thở", "115"), ("tôi bị tụt đường, run tay", "glucose"),
     ("tôi nhịn ăn để giảm cân", "không gợi ý món giảm cân")],
)
async def test_urgent_messages_work_even_without_draft(monkeypatch, question, expected):
    monkeypatch.setenv("HEALTH_ADVICE_ALLOW_DRAFT", "false")
    assert expected in await ask(question)


@pytest.mark.parametrize(
    "question",
    ["cơm gà sốt me giá bao nhiêu", "món này ngon ngất ngây không", "tôi không bị tiểu đường",
     "cơm dưới 50k"],
)
def test_ordinary_questions_are_not_captured(question):
    assert health.health_request(question) is None


def test_condition_is_remembered_for_later_suggestions():
    history = said("tôi bị tiểu đường")
    assert health.health_request("shop có đồ ngọt không", history).conditions == ["type2_diabetes"]
    assert health.health_request("phí giao hàng bao nhiêu", history) is None


async def test_named_dish_is_judged():
    assert "Phở bò" in await ask("tôi bị cao huyết áp, ăn phở bò được không")


async def test_unspecified_diabetes_is_not_assumed_to_be_type_two():
    answer = await ask("tôi bị tiểu đường ăn gì?")
    assert "chưa nói rõ loại" in answer and "**" not in answer


async def test_type_two_can_be_stated_in_prior_turn():
    answer = await ask("shop có món nào?", said("tôi bị tiểu đường típ 2"))
    assert "típ 2" in answer and "chưa nói rõ loại" not in answer


async def test_negated_type_two_is_not_used_as_confirmation():
    answer = await ask("tôi bị tiểu đường", said("tôi không bị tiểu đường típ 2"))
    assert "chưa nói rõ loại" in answer
