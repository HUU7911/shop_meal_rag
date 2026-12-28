"""Cross-check every bundled evaluation set against the actual ingestion sources."""

import asyncio
from pathlib import Path

import pytest

from mb_01_api.app.integrations.file_product_client import FileProductClient
from mb_02_embedding.eval.run_eval import load_golden
from mb_03_ingestion.app.ingestion.loaders.document_loader import DocumentLoader
from mb_03_ingestion.app.ingestion.loaders.faq_loader import FAQLoader
from mb_03_ingestion.app.ingestion.loaders.policy_loader import PolicyLoader

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
EVAL = ROOT / "mb_02_embedding" / "eval"


def load_products(path):
    async def read():
        return [product async for product in FileProductClient(path).iter_all()]

    return asyncio.run(read())


@pytest.mark.parametrize("path", sorted(EVAL.glob("golden*.jsonl")), ids=lambda path: path.name)
def test_golden_references_are_valid_for_the_intent(path):
    products = load_products(DATA / "products/food.json")
    visible = {p.product_id for p in products if p.status != "HIDDEN"}
    knowledge = {
        str(item[key])
        for loader, key in (
            (FAQLoader(DATA / "faq"), "id"),
            (PolicyLoader(DATA / "policies"), "policy_id"),
            (DocumentLoader(DATA / "documents"), "document_id"),
        )
        for item in loader.load()
        if item.get("enabled", True)
    }
    valid = {"FAQ_POLICY": knowledge, "PRODUCT_SEARCH": visible, "PRODUCT_DETAIL": visible}
    for row in load_golden(path, None):
        expected = row["expected_doc_ids"]
        assert isinstance(expected, list) and len(expected) == len(set(expected)), row["id"]
        invalid = set(expected) - valid.get(row["expected_intent"], set())
        assert not invalid, f"{row['id']} invalid expected_doc_ids: {invalid}"
        assert not (expected and row.get("expect_no_context")), row["id"]


def test_product_labels_respect_variants_and_previous_price():
    products = load_products(DATA / "products/food.json")
    rows = {r["id"]: r for r in load_golden(EVAL / "golden_set.jsonl", None)}
    for key, name, price in [
        ("q009", "Cơm gà xối mỡ", None),
        ("q028", "Cơm gà xối mỡ", 45000),
        ("q030", "Trà đào cam sả", None),
        ("q035", "Bún bò Huế", None),
    ]:
        variants = {
            p.product_id
            for p in products
            if p.name.startswith(name)
               and p.status != "HIDDEN"
               and (price is None or p.price == price)
        }
        assert variants and set(rows[key]["expected_doc_ids"]) == variants, key
    assert not any("cơm sườn nướng" in p.name.lower() for p in products)
    assert rows["q029"]["expect_no_context"] and not rows["q029"]["expected_doc_ids"]
