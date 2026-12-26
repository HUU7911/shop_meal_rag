import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.types import HistoryTurn
from tests.unit.fakes import FakeProductClient, product
from tests.unit.test_rag_engine import build, req


@pytest.mark.parametrize(
    "q",
    ["tôi mua 1 và 2 thì hết bao nhiêu", "lay 1 + 2 tong bn", "món số 1 với số 2 giá bao nhiêu?"],
)
async def test_total(q):
    engine, llm = build(products=FileProductClient())
    first = await engine.invoke(req("tôi còn 40k thôi"))
    history = [HistoryTurn("user", "tôi còn 40k thôi"), HistoryTurn("assistant", first.answer)]
    result = await engine.invoke(req(q, history=history))
    assert result.intent == Intent.PRODUCT_DETAIL
    assert "55.000đ" in result.answer and "15.000đ" in result.answer
    assert [s.id for s in result.sources] == [s.id for s in first.sources[:2]]
    assert not llm.calls


@pytest.mark.parametrize(
    "line",
    [
        "{i}. **{name} (cay vừa):** {price} - Còn hàng.",
        "{i}. **{name} cay vừa**: {price}",
        "{i}. {name} (cay vừa) ({price})",
        "{i}. **{name} cay vừa** (Giá: {price})",
    ],
)
async def test_total_reads_llm_formatted_list(line):
    engine, llm = build(
        products=FakeProductClient(
            [product("a", "Canh bí đỏ cay vừa", 30000), product("b", "Phở bò cay vừa", 60000)]
        )
    )
    answer = "\n".join(
        line.format(i=i, name=name, price=price)
        for i, name, price in [(1, "Canh bí đỏ", "30.000đ"), (2, "Phở bò", "60.000đ")]
    )
    history = [HistoryTurn("user", "gợi ý món"), HistoryTurn("assistant", answer)]
    result = await engine.invoke(req("mua món 1 và 2 hết bao nhiêu tiền?", history=history))
    assert "90.000đ" in result.answer and not llm.calls


@pytest.mark.parametrize("q", ["tôi mua 1 và 2 thì hết bao nhiêu", "mua 1 và 9 hết bao nhiêu"])
async def test_missing_list(q):
    engine, llm = build()
    result = await engine.invoke(req(q))
    assert result.fallback_reason == "CLARIFY" and not llm.calls


async def test_live_prices_and_stock():
    client = FakeProductClient([product("a", "Cơm gà", 31000), product("b", "Cơm bò", 32000)])
    engine, _ = build(products=client)
    history = [HistoryTurn("assistant", "1. Cơm gà — 1đ\n2. Cơm bò — 2đ")]
    query = req("mua 1 và 2 hết bao nhiêu", history=history)
    assert "63.000đ" in (await engine.invoke(query)).answer
    client.items["b"].status = "OUT_OF_STOCK"
    assert "63.000đ" not in (await engine.invoke(query)).answer
    bad = await engine.invoke(req("mua 1 và 9 hết bao nhiêu", history=history))
    assert bad.fallback_reason == "CLARIFY"
