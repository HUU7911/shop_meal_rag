import asyncio

import pytest

from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.intent_router import IntentRouter
from mb_02_embedding.app.rag.query_processor import QueryProcessor
from mb_02_embedding.app.rag.spoken_numbers import normalize_spoken_prices

ROUTERS = [IntentRouter(), IntentRouter(enabled=True)]
PRODUCT = {Intent.PRODUCT_SEARCH, Intent.PRODUCT_DETAIL}


def route(router, question):
    query = asyncio.run(QueryProcessor().process(question, []))
    return router.route(query.standalone, query.filters), query.filters


@pytest.mark.parametrize("router", ROUTERS)
@pytest.mark.parametrize(
    "question",
    ["cháo gà", "cháo sườn bao nhiêu", "cho mình một tô cháo", "chao ga",
     "cơm tấm từ 30 đến 50 nghìn"],
)
def test_dishes_are_product_questions(router, question):
    assert route(router, question)[0] in PRODUCT


@pytest.mark.parametrize("router", ROUTERS)
def test_greeting_is_still_smalltalk(router):
    assert route(router, "chào shop")[0] == Intent.SMALLTALK


@pytest.mark.parametrize(
    ("question", "maximum"),
    [("khoảng 50 nghìn ăn gì", 50000), ("cơm dưới năm mươi nghìn", 49999),
     ("tầm ba lăm ngàn", 35000)],
)
def test_spoken_and_approximate_budgets(question, maximum):
    assert route(ROUTERS[0], question)[1]["max_price"] == maximum


@pytest.mark.parametrize("text", ["cơm ba chỉ", "chè ba màu", "trăm hai nghìn"])
def test_dish_names_stay_unchanged(text):
    assert normalize_spoken_prices(text) == text