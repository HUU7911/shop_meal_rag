import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.query_processor import extract_filters
from mb_02_embedding.app.rag.types import HistoryTurn
from tests.unit.fakes import FakeLLM, FakeProductClient, FakeRetriever, product, product_hit
from tests.unit.test_rag_engine import build, req


@pytest.mark.parametrize(
    "q",
    [
        "tôi còn 50k thôi",
        "minh chi con 50k",
        "còn đúng 50 nghìn",
        "ví còn 50.000đ",
        "50k ăn được gì?",
        "tôi có 50k thì ăn được món gì?",
        "có 50k mua được món nào không?",
        "50k đổ lại",
        "không có cơm 50k à",
        "cơm 50k có không",
    ],
)
def test_spoken_budget(q):
    assert extract_filters(q) == {"max_price": 50000}


@pytest.mark.parametrize("q", ["đơn 50", "còn 50 phần", "phí ship 50k à", "mã giảm 50k"])
def test_not_a_menu_budget(q):
    assert "max_price" not in extract_filters(q)


async def test_budget_after_greeting_and_rice_followup():
    retriever = FakeRetriever([product_hit("SM-0370")])
    engine, llm = build(retriever, FakeLLM("Không có món nào."), FileProductClient())
    history = [HistoryTurn("user", "hi"), HistoryTurn("assistant", "Xin chào!")]
    for question in ["tôi còn 50k thôi", "không có cơm 50k à"]:
        res = await engine.invoke(req(question, history=history))
        assert res.intent == Intent.PRODUCT_SEARCH and res.fallback_reason is None
        assert res.trace.filters["max_price"] == 50000
        assert 1 <= len(res.sources) <= 5
        for source in res.sources:
            item = await engine.product_client.get(source.id)
            assert item.price <= 50000 and item.status == "AVAILABLE"
            assert item.name in res.answer
            if "cơm" in question:
                assert item.name.startswith("Cơm ")
        history.extend([HistoryTurn("user", question), HistoryTurn("assistant", res.answer)])
    assert not llm.calls and not retriever.calls


async def test_budget_includes_limit_but_skips_unavailable_and_expensive_items():
    products = FakeProductClient(
        [
            product("a", "Cơm gà", 50000),
            product("b", "Cơm bò", 50001),
            product("c", "Cơm cá", 35000, "OUT_OF_STOCK"),
            product("d", "Cơm tấm", 32000, "HIDDEN"),
        ]
    )
    engine, _ = build(products=products)
    res = await engine.invoke(req("Mình chỉ còn 50k"))
    assert [s.id for s in res.sources] == ["a"] and "50.000đ" in res.answer


async def test_rice_over_budget_never_returns_unrelated_items():
    engine, _ = build(products=FakeProductClient([product("a", "Trà sữa", 25000)]))
    res = await engine.invoke(req("cơm 30k có không"))
    assert not res.sources and "Trà sữa" not in res.answer and "30.000đ" in res.answer


async def test_budget_checks_later_pages_and_prioritizes_main_dishes():
    class Menu:
        async def search(self, *, max_price, page, size):
            assert max_price == 50000
            if page == 1:
                drinks = [product(str(i), "Trà đào", 15000) for i in range(size)]
                for drink in drinks:
                    drink.category = "Đồ uống"
                    drink.product_type = "Trà"
                return drinks, size + 1
            assert page == 2
            return [product("rice", "Cơm gà", 45000)], size + 1

    engine, _ = build(products=Menu())
    result = await engine.invoke(req("50k ăn được gì?"))
    assert result.sources[0].id == "rice"
