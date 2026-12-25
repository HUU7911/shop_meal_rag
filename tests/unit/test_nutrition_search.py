import asyncio

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.app.rag.tools.nutrition_search import nutrition_answer, parse_need


def ask(question):
    return asyncio.run(nutrition_answer(FileProductClient(), question))


def test_protein_with_budget():
    answer = ask("món nhiều đạm ít béo dưới 70k")
    assert "đạm khoảng" in answer and "ước tính" in answer


def test_vegetarian():
    assert "gia vị" in ask("quán có món chay không")


def test_ignores_other_questions():
    assert parse_need("phí giao hàng bao nhiêu") is None
    assert parse_need("mình không ăn chay") is None