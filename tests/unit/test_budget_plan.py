import re

import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.app.rag.tools.budget_plan import budget_plan_answer, parse_budget_plan
from mb_02_embedding.app.rag.types import HistoryTurn

DINNER = "400k cho 4 người ăn tối"


def client():
    return FileProductClient("data/products/food.json")


def said(*questions):
    return [t for q in questions for t in (HistoryTurn("user", q), HistoryTurn("assistant", "..."))]


def prices(answer):
    return [int(p.replace(".", "")) for p in re.findall(r"^\d\. .*— ([\d.]+)đ", answer, re.M)]


@pytest.mark.parametrize(
    ("question", "total", "people"),
    [
        (DINNER, 400_000, 4),
        ("bốn người ăn tối bốn trăm nghìn", 400_000, 4),
        ("mỗi người 50k, nhóm 3 người", 150_000, 3),
        ("1 triệu rưỡi cho 6 người", 1_500_000, 6),
        ("combo 200.000", 200_000, None),
        ("với 400k tôi có thể chọn những món ăn gì cho bữa chiều", 400_000, None),
    ],
)
def test_parse(question, total, people):
    plan = parse_budget_plan(question)
    assert (plan.total, plan.people) == (total, people)


@pytest.mark.parametrize(
    "question",
    ["cơm dưới 50k", "dưới 50.000", "khoảng 50 nghìn ăn gì", "phí ship 30k cho 2 người",
     "4 người ăn gì", "3 món tổng 500 calo", "bữa sáng dưới 30k"],
)
def test_other_questions_are_not_captured(question):
    assert parse_budget_plan(question) is None


async def test_one_main_per_person_within_budget():
    answer = await budget_plan_answer(client(), DINNER)
    assert len(prices(answer)) == 6  # 4 món chính, 2 món kèm
    assert 320_000 <= sum(prices(answer)) <= 360_000  # chừa 10% phí giao hàng


async def test_requested_count_is_respected():
    answer = await budget_plan_answer(client(), "3 món tổng 150k")
    assert len(prices(answer)) == 3 and sum(prices(answer)) <= 150_000


async def test_budget_too_small_is_explained():
    assert "cần ít nhất" in await budget_plan_answer(client(), "20k cho 4 người")


@pytest.mark.parametrize(
    ("question", "total", "people"),
    [("vậy 300k thì sao", 300_000, 4), ("6 người thì sao", 400_000, 6)],
)
def test_follow_up(question, total, people):
    plan = parse_budget_plan(question, said(DINNER))
    assert (plan.total, plan.people) == (total, people)


def test_follow_up_is_dropped_after_topic_change():
    assert parse_budget_plan("vậy 300k thì sao", said(DINNER, "phí giao hàng bao nhiêu")) is None


def category_of():
    import json
    from pathlib import Path

    rows = json.loads(Path("data/products/product_knowledge_clean.json").read_text("utf-8"))
    return {r["ten"]: r["danh_muc"] for r in rows}


def chosen(answer):
    return [category_of()[n] for n in re.findall(r"\*\*(.+?)\*\*", answer)]


@pytest.mark.parametrize("question", [DINNER, "600k cho 6 người ăn trưa"])
async def test_no_breakfast_dishes_for_lunch_or_dinner(question):
    assert "Ăn sáng" not in chosen(await budget_plan_answer(client(), question))


async def test_breakfast_uses_breakfast_mains():
    answer = await budget_plan_answer(client(), "200k cho 3 người ăn sáng")
    assert not {"Cơm", "Món chính"} & set(chosen(answer))


def test_meal_time_is_kept_and_changed_by_follow_up():
    assert parse_budget_plan("vậy 300k thì sao", said(DINNER)).meal == "chinh"
    assert parse_budget_plan("ăn sáng thì sao", said(DINNER)).meal == "sang"
    assert parse_budget_plan("tôi có 200k cho 2 người").meal is None


async def test_explicit_dessert_and_drink_are_required_not_merely_allowed():
    answer = await budget_plan_answer(
        client(), "gợi ý bữa tối cho 2 người với 150k có tráng miệng và đồ uống"
    )
    categories = chosen(answer)
    assert "Tráng miệng" in categories and "Đồ uống" in categories
    assert sum(prices(answer)) <= 150_000


async def test_unaffordable_dessert_is_not_silently_omitted():
    answer = await budget_plan_answer(client(), "gợi ý bữa tối cho 2 người với 30k có tráng miệng")
    assert "chưa ghép được" in answer and "ngân sách" in answer


def test_negated_dessert_and_drinks_are_not_required():
    plan = parse_budget_plan("bữa tối 150k cho 2 người, không ăn tráng miệng, không muốn đồ uống")
    assert plan is not None and not plan.dessert and not plan.drinks


async def test_tight_budget_may_use_the_reserve():
    answer = await budget_plan_answer(client(), "2 món tổng 39k")
    assert "cần ít nhất" in answer or sum(prices(answer)) <= 39_000


async def test_breakfast_follow_up_prefers_breakfast_dishes():
    answer = await budget_plan_answer(client(), "ăn sáng thì sao", said(DINNER))
    assert chosen(answer).count("Ăn sáng") >= 2
    assert sum(prices(answer)) <= 360_000


async def test_cooking_budget_question_is_not_misrouted_to_desserts():
    from tests.unit.test_rag_engine import build, req

    engine, llm = build(products=client())
    result = await engine.invoke(req(
        "tôi có 100k hãy đề xuất cho tôi nấu 1 bữa cơm, có đầy đủ thịt, canh, tráng miệng"
    ))
    assert result.fallback_reason == "CLARIFY"
    assert "giá nguyên liệu" in result.answer and "món bán sẵn" in result.answer
    assert not llm.calls


async def test_nonspicy_request_is_not_answered_with_less_spicy_products():
    from tests.unit.test_rag_engine import build, req

    engine, llm = build(products=client())
    result = await engine.invoke(req("có món nào không cay không?"))
    assert result.fallback_reason == "CLARIFY"
    assert "hoàn toàn không cay" in result.answer and "ít cay" not in result.answer
    assert not result.sources and not llm.calls
