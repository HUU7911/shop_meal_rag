import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.app.rag.tools.dessert_search import dessert_answer, wants_dessert


def client():
    return FileProductClient("data/products/food.json")


@pytest.mark.parametrize(
    "question",
    ["shop có đồ ngọt không", "co mon trang mieng nao khong", "đồ ngọt dưới 30k"],
)
def test_detects_dessert_questions(question):
    assert wants_dessert(question)


@pytest.mark.parametrize(
    "question", ["tôi kiêng đồ ngọt", "mình không ăn đồ ngọt", "trà sữa ít ngọt", "cơm gà"]
)
def test_ignores_other_questions(question):
    assert not wants_dessert(question)


async def test_lists_only_desserts():
    answer = await dessert_answer(client(), "shop có đồ ngọt không")
    assert "Chè" in answer and "Canh" not in answer and "Nước ép" not in answer


async def test_price_limit_without_match_is_explained():
    assert "chưa thấy" in await dessert_answer(client(), "đồ ngọt dưới 1k")