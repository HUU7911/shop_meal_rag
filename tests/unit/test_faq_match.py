import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from mb_02_embedding.app.rag.faq_match import exact_faq
from mb_02_embedding.app.rag.types import Hit
from mb_02_embedding.eval.metrics import threshold_sweep
from mb_03_ingestion.app.ingestion.chunking import chunk_faq
from tests.unit.fakes import FakeRetriever
from tests.unit.test_rag_engine import build, req


def ordering():
    source = Path(__file__).resolve().parents[2] / "data/faq/faq_order.json"
    item = next(x for x in json.loads(source.read_text("utf8")) if x["id"] == "faq-order-001")
    c = chunk_faq(item)[0]
    return Hit(c.chunk_id, c.document_id, "FAQ", c.title, c.text, 0.2, "rrf")


@pytest.mark.parametrize(
    "q",
    ["dat mon online kieu gi", "Cách đặt món như thế nào?", "Tôi muốn đặt món thì làm thế nào?"],
)
async def test_ordering_uses_retrieved_faq_with_real_source(q):
    hit = ordering()
    engine, llm = build(FakeRetriever([hit]), retrieval_score_threshold=0.4)
    engine.reranker = Mock(enabled=True)
    result = await engine.invoke(req(q))
    engine.reranker.rerank.assert_not_called()
    assert result.fallback_reason is None
    assert [s.id for s in result.sources] == [hit.document_id]
    assert "giỏ hàng" in llm.last_messages[-1]["content"]
    assert result.trace.retrieved[0].rerank_score is None


@pytest.mark.parametrize(
    "q", ["dat mon online kieu gi khi het hang", "huy dat mon online", "dat mon truoc 2 ngay"]
)
async def test_qualifiers_still_require_relevance(q):
    hit = ordering()
    hit.rerank_score = 0.017883
    engine, llm = build(FakeRetriever([hit]))
    engine.reranker = Mock(enabled=True)
    engine.reranker.rerank.return_value = [hit]
    result = await engine.invoke(req(q))
    assert result.fallback_reason == "NO_CONTEXT"
    assert llm.calls == 0


def test_no_fabricated_or_ambiguous_faq():
    q = "dat mon online kieu gi"
    assert exact_faq(q, []) is None
    assert exact_faq(q, [ordering(), ordering()]) is None
    hit = ordering()
    hit.content_type = "PRODUCT"
    assert exact_faq(q, [hit]) is None


def test_indexed_faq_alias_matches_only_the_complete_question():
    chunk = chunk_faq(
        {
            "id": "faq-delivery-fee-001",
            "question": "Shop Meal tính phí giao hàng theo khoảng cách như thế nào?",
            "answer": "Dưới 3 km, phí giao tiêu chuẩn là 15.000đ.",
            "aliases": ["ship tính tiền sao"],
        }
    )[0]
    hit = Hit(chunk.chunk_id, chunk.document_id, "FAQ", chunk.title, chunk.text, 0.2,
              "rrf", payload=chunk.to_dict())

    assert "ship tính tiền sao" in chunk.embed_text
    assert exact_faq("SHIP TINH TIEN SAO?", [hit]).document_id == chunk.document_id
    assert exact_faq("ship tính tiền sao nếu có mã giảm giá", [hit]) is None
    assert exact_faq("ship tính tiền sao", [hit, hit]) is None


def test_sweep_distinguishes_direct_faq_from_unscored_results():
    hit = ordering()
    match = exact_faq("dat mon online kieu gi", [hit])
    rows = threshold_sweep([({hit.document_id}, [match])], [[hit]])
    assert all(r["correct_first_pct"] == 100 and not r["false_accept_pct"] for r in rows)
