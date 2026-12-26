import json
from unittest.mock import AsyncMock

import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_01_api.app.integrations.json_product_client import JsonProductClient
from mb_01_api.app.integrations.product_client import ProductInfo
from mb_02_embedding.app.rag.tools.product_detail import product_detail
from mb_02_embedding.app.rag.tools.product_search import product_search


@pytest.mark.parametrize("client_type", [FileProductClient, JsonProductClient])
async def test_filter_before_pagination_preserves_detail_and_ingestion(tmp_path, client_type):
    path = tmp_path / "menu.json"
    rows = [
        {"product_id": "a", "name": "Trà đào", "status": "HIDDEN", "price": 30000},
        {"product_id": "b", "name": "Trà cam", "status": "AVAILABLE", "price": 35000},
        {"product_id": "c", "name": "Trà gừng", "status": "OUT_OF_STOCK", "price": 40000},
    ]
    path.write_text(json.dumps(rows), encoding="utf-8")
    client = client_type(path)
    page, total = await client.search(keyword="tra", size=1)
    assert total == 2
    assert [item.product_id for item in page] == ["b"]
    assert [item.product_id async for item in client.iter_all()] == ["a", "b", "c"]
    assert (await product_detail(client, "a")).data["status"] == "HIDDEN"
    results = await product_search(
        client, keyword="tra", filters={"min_price": 38000}, product_ids=[]
    )
    assert [result.ref_id for result in results] == ["c"]


@pytest.mark.parametrize(
    ("keyword", "ids"),
    [("tra", []), ("do uong", []), (None, ["a", "b"]), (None, []), ("do uong", ["a"])],
)
async def test_hidden_excluded_across_all_search_paths(keyword, ids):
    hidden = ProductInfo("a", "Trà đào", "", "", "", 30000, "hidden ")
    visible = ProductInfo("b", "Trà cam", "", "", "", 35000, "AVAILABLE")
    client = AsyncMock()
    client.search.return_value = ([hidden, visible], 2)
    client.get.side_effect = {"a": hidden, "b": visible}.__getitem__
    results = await product_search(client, keyword=keyword, product_ids=ids, filters={})
    assert [result.ref_id for result in results] == ["b"]


@pytest.mark.parametrize("ids", [[], ["missing-id"]])
@pytest.mark.parametrize("keyword", ["sushi", "món sushi", "món ăn sushi"])
async def test_unknown_dish_does_not_suggest_unrelated_items(ids, keyword):
    drink = ProductInfo("b", "Trà cam", "", "Đồ uống", "", 35000, "AVAILABLE")
    client = AsyncMock()
    client.search.side_effect = [([], 0), ([drink], 1)]
    client.get.return_value = None
    assert await product_search(client, keyword=keyword, product_ids=ids, filters={}) == []
    assert client.search.await_count == 1
    assert client.search.await_args.kwargs["keyword"] == "sushi"


async def test_general_meal_search_can_suggest_food_without_retrieval_hits():
    drink = ProductInfo("a", "Trà cam", "", "Đồ uống", "", 35000, "AVAILABLE")
    meal = ProductInfo("b", "Cơm gà", "", "Cơm", "", 40000, "AVAILABLE")
    client = AsyncMock()
    client.search.side_effect = [([], 0), ([drink, meal], 2)]
    results = await product_search(client, keyword="ăn trưa", product_ids=[], filters={})
    assert [result.ref_id for result in results] == ["b"]


async def test_all_hidden_has_no_recommendations():
    hidden = ProductInfo("a", "Trà đào", "", "", "", 30000, "HIDDEN")
    client = AsyncMock()
    client.search.return_value = ([hidden], 1)
    client.get.return_value = hidden
    assert await product_search(client, keyword="tra", product_ids=["a"], filters={}) == []
