import json

import pytest

from mb_01_api.app.core.errors import UpstreamUnavailableError
from mb_01_api.app.integrations.file_product_client import FileProductClient


@pytest.mark.parametrize(
    "bad",
    [
        {"unexpected": []},
        {"products": "not a list"},
        [{"name": "no ID"}],
        [{"product_id": "p1", "name": "first"}, {"product_id": "p1", "name": "last"}],
    ],
)
def test_reject_incomplete_product_snapshot(tmp_path, bad):
    source = tmp_path / "products.json"
    source.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(UpstreamUnavailableError):
        FileProductClient(source).count()


@pytest.mark.asyncio
async def test_rice_under_budget_precedes_unrelated_vector_hits():
    from mb_01_api.app.integrations.file_product_client import FileProductClient
    from mb_02_embedding.app.rag.query_processor import extract_filters, semantic_query
    from mb_02_embedding.app.rag.tools.product_search import product_search

    question = "Gợi ý món cơm dưới 50k"
    result = await product_search(
        FileProductClient(),
        product_ids=["SM-0321"],
        filters=extract_filters(question),
        keyword=semantic_query(question),
    )
    assert result
    assert all(r.title.startswith("Cơm ") and r.data["price"] < 50000 for r in result)
