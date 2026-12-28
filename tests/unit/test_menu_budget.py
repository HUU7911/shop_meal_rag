import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.query_processor import QueryProcessor, extract_filters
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
        "tôi còn 50k mà đói wa",
        "mình chỉ còn 50k, đói quá",
        "đói quá, còn đúng 50k",
        "mình còn 50k đói ghê",
    ],
)
def test_spoken_budget(q):
    assert extract_filters(q) == {"max_price": 50000}


@pytest.mark.parametrize(
    "q", ["đơn 50", "còn 50 phần", "phí ship 50k à", "mã giảm 50k", "đói quá, phí ship 50k"]
)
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


@pytest.mark.parametrize(
    "question",
    [
        "menu hôm nay là gì",
        "MENU HOM NAY LA GI?",
        "Thực đơn hôm nay có những món gì?",
        "menu nay có gi",
        "thực đơn nay có gì",
        "menu bữa nay có món gì",
        "hôm nay còn món gì",
        "hôm nay có gì",
        "Hôm nay quán có gì?",
        "bữa nay còn gì",
        "món ăn hôm nay có gì",
        "Gợi ý cho mình vài món ăn ngon ở Shop Meal",
        "hôm nay quán bán những món nào?",
        "tôi muốn xem menu",
    ],
)
async def test_menu_after_greeting_lists_only_available_items(question):
    products = FakeProductClient(
        [
            product("rice", "Cơm gà", 45_000),
            product("porridge", "Cháo gà", 28_000, "IN_STOCK"),
            product("soldout", "Cơm bò", 35_000, "OUT_OF_STOCK"),
            product("hidden", "Cơm cá", 30_000, "HIDDEN"),
        ],
    )
    retriever = FakeRetriever()
    engine, llm = build(retriever, FakeLLM(), products)
    history = [HistoryTurn("user", "hi"), HistoryTurn("assistant", "Xin chào!")]

    result = await engine.invoke(req(question, history=history))

    assert result.intent == Intent.PRODUCT_SEARCH and result.fallback_reason is None
    assert [(source.id, source.title) for source in result.sources] == [
        ("porridge", "Cháo gà"),
        ("rice", "Cơm gà"),
    ]
    assert "1. **Cháo gà** — 28.000đ" in result.answer
    assert "2. **Cơm gà** — 45.000đ" in result.answer
    assert "Cơm bò" not in result.answer and "Cơm cá" not in result.answer
    assert not llm.calls and not retriever.calls


async def test_menu_reports_when_everything_is_sold_out():
    engine, _ = build(products=FakeProductClient([product(status="OUT_OF_STOCK")]))

    result = await engine.invoke(req("menu hôm nay là gì"))

    assert result.fallback_reason == "NO_CONTEXT" and not result.sources
    assert "chưa tìm thấy món nào đang còn hàng" in result.answer


async def test_noodle_question_lists_available_noodles_with_prices():
    products = FakeProductClient([
        product("noodles", "Mì xào bò", 40000),
        product("bread", "Bánh mì thịt", 25000),
        product("sold", "Mì Ý", 45000, "OUT_OF_STOCK"),
    ])
    engine, llm = build(products=products)
    result = await engine.invoke(req("quán có món mì không và giá bao nhiêu"))
    assert [(source.id, source.title) for source in result.sources] == [("noodles", "Mì xào bò")]
    assert "40.000đ" in result.answer and "Bánh mì" not in result.answer
    assert not llm.calls


async def test_generic_price_limit_excludes_sold_out_items():
    products = FakeProductClient([
        product("available", "Cơm gà", 35000),
        product("sold", "Cơm bò", 30000, "OUT_OF_STOCK"),
        product("expensive", "Cơm cá", 40000),
    ])
    engine, _ = build(products=products)
    result = await engine.invoke(req("món nào dưới 40k?"))
    assert [source.id for source in result.sources] == ["available"]
    assert "Cơm bò" not in result.answer and "Cơm cá" not in result.answer


async def test_menu_question_under_budget_lists_multiple_dishes():
    engine, _ = build(products=FakeProductClient([
        product("a", "Cháo gà", 27000), product("b", "Cháo sườn", 29000),
        product("c", "Cơm gà", 30000),
    ]))
    result = await engine.invoke(req("thực đơn còn món nào dưới 30k?"))
    assert [s.id for s in result.sources] == ["a", "b"]
    assert result.trace.tools_called == ["product_search"]


@pytest.mark.parametrize(
    "question", ["quán có những loại đồ uống nào?", "có nước uống nào dưới 30k?"]
)
async def test_drink_lists_are_filtered_by_category_stock_and_price(question):
    drink = product("drink", "Trà đào", 25000)
    drink.category = "Đồ uống"
    unavailable = product("sold", "Nước cam", 20000, "OUT_OF_STOCK")
    unavailable.category = "Đồ uống"
    items = [drink, unavailable, product("food", "Cơm gà", 22000)]
    engine, _ = build(products=FakeProductClient(items))
    result = await engine.invoke(req(question))
    assert [source.id for source in result.sources] == ["drink"]
    assert "Cơm gà" not in result.answer and "Nước cam" not in result.answer


@pytest.mark.parametrize(
    "question",
    ["Xem thực đơn hôm nay ở đâu?", "Menu hôm nay có món chay không?",
     "Cơm gà dưới 50k", "Hôm nay có khuyến mãi gì?"],
)
async def test_menu_listing_does_not_capture_specific_questions(question):
    parsed = await QueryProcessor().process(question, [])

    assert not parsed.menu_listing
