import re

import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.app.rag.tools.meal_plan import meal_plan_answer, parse_plan
from mb_02_embedding.app.rag.types import HistoryTurn

GYM = "tôi là một gymer hãy chọn cho tôi 5 món ăn có tổng lượng calo tầm 500"


def client():
    return FileProductClient("data/products/food.json")


def total(answer):
    return int(re.search(r"Tổng: khoảng (\d+) kcal", answer)[1])


@pytest.mark.parametrize(
    ("question", "count", "target"),
    [
        (GYM, 5, 500),
        ("3 món khoảng 1.500 calo", 3, 1500),
        ("chọn năm món tổng hai trăm calo", 5, 200),
        ("combo dưới 900 kcal", 3, 900),
    ],
)
def test_parse(question, count, target):
    plan = parse_plan(question)
    assert (plan.count, plan.target) == (count, target)


@pytest.mark.parametrize(
    "question", ["phở bò bao nhiêu calo", "món nào dưới 500 calo", "5 món dưới 50k", "món ít calo"]
)
def test_other_questions_are_not_captured(question):
    assert parse_plan(question) is None


async def test_impossible_request_says_so_and_offers_alternative():
    answer = await meal_plan_answer(client(), GYM)
    assert "chưa ghép được 5 món" in answer and "Nếu chọn" in answer
    assert 450 <= total(answer) <= 550


async def test_feasible_plan_has_requested_count_and_calories():
    answer = await meal_plan_answer(client(), "5 món tổng tầm 2000 calo cho người tập gym")
    assert len(re.findall(r"^\d\. ", answer, re.M)) == 5
    assert 1800 <= total(answer) <= 2200


async def test_required_dessert_and_drink_are_in_calorie_plan():
    from tests.unit.test_budget_plan import chosen

    answer = await meal_plan_answer(client(), "3 món tổng 800 calo có tráng miệng và đồ uống")
    categories = chosen(answer)
    assert "Tráng miệng" in categories and "Đồ uống" in categories
    assert 720 <= total(answer) <= 880


def test_negated_dessert_and_drinks_are_not_included():
    plan = parse_plan("3 món tổng 800 calo, không ăn tráng miệng, không muốn đồ uống")
    assert plan is not None and not plan.dessert and not plan.drinks


async def test_upper_limit_is_respected():
    assert total(await meal_plan_answer(client(), "3 món dưới 900 calo")) <= 900


def said(*questions):
    return [t for q in questions for t in (HistoryTurn("user", q), HistoryTurn("assistant", "..."))]


@pytest.mark.parametrize(
    ("question", "count", "target"),
    [
        ("vậy thì 1000 calo thì sao", 5, 1000),
        ("còn 1.500 thì sao?", 5, 1500),
        ("3 món thôi", 3, 500),
        ("vậy một nghìn calo", 5, 1000),
    ],
)
def test_follow_up_keeps_previous_request(question, count, target):
    plan = parse_plan(question, said(GYM))
    assert (plan.count, plan.target, plan.protein_first) == (count, target, True)


@pytest.mark.parametrize("question", ["phở bò bao nhiêu calo", "dưới 400k", "chọn 2", "cảm ơn"])
def test_unrelated_question_is_not_a_follow_up(question):
    assert parse_plan(question, said(GYM)) is None


def test_follow_up_needs_a_recent_plan():
    assert parse_plan("vậy 1000 calo thì sao") is None
    assert parse_plan("vậy 1000 calo thì sao", said(GYM, "phí giao hàng bao nhiêu")) is None


async def test_follow_up_answer():
    answer = await meal_plan_answer(client(), "vậy thì 1000 calo thì sao", said(GYM))
    assert len(re.findall(r"^\d\. ", answer, re.M)) == 5
    assert 900 <= total(answer) <= 1100
