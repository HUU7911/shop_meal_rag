"""Chi tiết món phải được xác định theo phiên bản, kể cả khi top K chỉ có một món."""

import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.types import HistoryTurn
from tests.unit.fakes import FakeProductClient, FakeRetriever, product, product_hit
from tests.unit.test_rag_engine import build, build_extractive, req

PRICE = "Cơm gà xối mỡ giá bao nhiêu?"
STOCK = "Món này còn hàng không?"


def history(reply):
    return [HistoryTurn("user", PRICE), HistoryTurn("assistant", reply)]


async def test_same_price_followup_requires_choice_even_if_only_large_portion_is_retrieved():
    engine, llm = build(FakeRetriever([product_hit("SM-0404")]), products=FileProductClient())
    result = await engine.invoke(req(STOCK, history=history("45.000đ")))
    assert result.intent is Intent.PRODUCT_DETAIL
    assert result.fallback_reason == "CLARIFY" and llm.calls == 0
    assert "phần lớn" not in result.answer and "37.000đ" not in result.answer
    assert "cay vừa" in result.answer and "phần nhỏ" in result.answer
    assert "hết hàng" not in result.answer


@pytest.mark.parametrize("choice", ["chọn 2", "phần nhỏ", "chon phan nho"])
async def test_clarification_accepts_a_number_or_variant_name(choice):
    engine = build_extractive(FakeRetriever([product_hit("SM-0404")]), FileProductClient())
    first = await engine.invoke(req(STOCK, history=history("45k")))
    result = await engine.invoke(req(choice, history=history(first.answer)))
    assert [s.id for s in result.sources] == ["SM-0469"]
    assert "đang còn hàng" in result.answer


async def test_family_name_alone_asks_for_clarification_and_does_not_list_hidden_products():
    client = FakeProductClient(
        [
            product("A", "Cơm gà xối mỡ phần nhỏ"),
            product("B", "Cơm gà xối mỡ phần lớn", status="OUT_OF_STOCK"),
            product("C", "Cơm gà xối mỡ phần ẩn", status="HIDDEN"),
        ]
    )
    engine = build_extractive(FakeRetriever([product_hit("B")]), client)
    result = await engine.invoke(req("Cơm gà xối mỡ còn hàng không?"))
    assert result.fallback_reason == "CLARIFY"
    assert "phần nhỏ" in result.answer and "phần lớn" in result.answer
    assert "phần ẩn" not in result.answer


@pytest.mark.parametrize("reply", ["Cơm gà xối mỡ phần nhỏ giá 45.000đ", "SM-0469 còn hàng"])
async def test_named_variant_from_previous_reply_overrides_wrong_retrieval(reply):
    engine = build_extractive(FakeRetriever([product_hit("SM-0404")]), FileProductClient())
    result = await engine.invoke(req(STOCK, history=history(reply)))
    assert [s.id for s in result.sources] == ["SM-0469"]
    assert "đang còn hàng" in result.answer


async def test_explicit_variant_overrides_previous_price_and_ranking():
    engine = build_extractive(FakeRetriever([product_hit("SM-0469")]), FileProductClient())
    result = await engine.invoke(
        req("Cơm gà xối mỡ phần lớn còn hàng không?", history=history("45k"))
    )
    assert [s.id for s in result.sources] == ["SM-0404"]
    assert "37.000đ" in result.answer and "đã hết hàng" in result.answer


async def test_unique_price_resolves_variant_without_using_historical_stock():
    engine = build_extractive(FakeRetriever([product_hit("SM-0469")]), FileProductClient())
    result = await engine.invoke(req("mon nay con hang khong", history=history("37.000đ")))
    assert [s.id for s in result.sources] == ["SM-0404"]
    assert "đã hết hàng" in result.answer


@pytest.mark.parametrize("question", ["món số 1 có những gì", "món 1 giá bao nhiêu?"])
async def test_numbered_detail_resolves_the_item_in_the_last_menu(question):
    items = FakeProductClient([product("first", "Cháo sườn phần lớn", 27000),
                               product("other", "Đậu hũ sốt cà cay vừa", 42000)])
    engine, _ = build(products=items)
    hist = [HistoryTurn("assistant", "1. **Cháo sườn phần lớn** — 27.000đ\n"
                                     "2. **Đậu hũ sốt cà cay vừa** — 42.000đ")]
    result = await engine.invoke(req(question, history=hist))
    assert [source.id for source in result.sources] == ["first"]
    assert "Cháo sườn phần lớn" in result.trace.standalone_question
    assert question in result.trace.standalone_question


@pytest.mark.parametrize("hist", [[], [HistoryTurn("assistant", "1. Cháo gà — 28.000đ")]])
async def test_unknown_number_asks_for_clarification_without_guessing(hist):
    engine, llm = build(products=FileProductClient())
    result = await engine.invoke(req("món số 3 có những gì", history=hist))
    assert result.fallback_reason == "CLARIFY" and not result.sources
    assert "tên món" in result.answer and not llm.calls
