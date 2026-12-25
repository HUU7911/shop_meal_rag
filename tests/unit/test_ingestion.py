import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from mb_01_api.app.integrations.product_client import ProductInfo
from mb_03_ingestion.app.ingestion import pipeline
from mb_03_ingestion.app.ingestion.chunking import (
    chunk_document,
    chunk_faq,
    chunk_policy,
    chunk_product,
)
from mb_03_ingestion.app.ingestion.cleaner import clean_record
from mb_03_ingestion.app.ingestion.indexing import Indexer
from mb_03_ingestion.app.ingestion.loaders.document_loader import DocumentLoader
from mb_03_ingestion.app.ingestion.loaders.faq_loader import FAQLoader
from mb_03_ingestion.app.ingestion.loaders.policy_loader import PolicyLoader
from mb_03_ingestion.app.ingestion.loaders.product_loader import ProductLoader
from mb_03_ingestion.app.ingestion.registry import IngestionRegistry, _utcnow

_REPO_ROOT = Path(__file__).resolve().parents[2]
# ---------- Unit tests cơ bản ----------


def test_faq_loader():
    loader = FAQLoader()
    records = loader.load()
    assert len(records) >= 30
    for r in records:
        assert "id" in r and "question" in r and "answer" in r


def test_policy_loader():
    loader = PolicyLoader()
    records = loader.load()
    assert len(records) >= 3
    ids = {r["policy_id"] for r in records}
    assert "cancellation" in ids
    assert "delivery" in ids
    assert "privacy" in ids


def test_document_loader(tmp_path=None):
    loader = DocumentLoader()
    records = loader.load()
    assert isinstance(records, list)


def test_product_loader():
    class FakeProductClient:
        def iter_all(self, page_size=100):
            yield ProductInfo(
                product_id="test-p1",
                name="Trà đào cam sả",
                description="Thanh mát",
                category="DRINK",
                product_type="DRINK",
                price=30000,
                status="AVAILABLE",
            )

    loader = ProductLoader(client=FakeProductClient())
    records = asyncio.run(loader.load_all())
    assert len(records) == 1
    assert records[0]["product_id"] == "test-p1"
    assert records[0]["price"] == 30000
    assert loader.last_error is None


def test_cleaner_valid_faq():
    raw = {
        "id": "faq-test-01",
        "question": "<b>Làm sao để đặt món?</b>",
        "answer": "Vào app và chọn món.",
        "keywords": ["đặt món", " "],
    }
    cleaned = clean_record(raw)
    assert cleaned is not None
    assert cleaned["question"] == "Làm sao để đặt món?"
    assert cleaned["keywords"] == ["đặt món"]
    assert cleaned["enabled"] is True


def test_cleaner_invalid_record():
    assert clean_record({}) is None
    assert clean_record("not a dict") is None
    assert clean_record({"unknown_field": 123}) is None


def test_chunk_faq():
    item = {
        "id": "faq-01",
        "question": "Có ship không?",
        "answer": "Có, phí 15k.",
        "keywords": ["ship", "giao hàng"],
        "category": "DELIVERY",
    }
    chunks = chunk_faq(item)
    assert len(chunks) == 1
    c = chunks[0]
    assert c.document_id == "faq-01"
    assert c.chunk_index == 0
    assert c.content_type == "FAQ"
    assert "ship" in c.embed_text
    assert c.enabled is True
    assert "embed_text" not in c.to_dict()


def test_chunk_policy():
    markdown = """
## 1. Điều kiện hủy
Khách được hủy khi quán chưa làm.

## 2. Hoàn tiền
Hoàn tiền về thẻ trong 3 ngày.
"""
    meta = {"policy_id": "test_pol", "title": "Chính sách thử nghiệm", "version": "1.0"}
    chunks = chunk_policy(markdown, meta)
    assert len(chunks) == 2
    assert chunks[0].title == "Chính sách thử nghiệm"
    assert "Điều kiện hủy" in chunks[0].text
    assert "Hoàn tiền" in chunks[1].text
    assert chunks[0].chunk_index == 0
    assert chunks[1].chunk_index == 1


def test_chunk_policy_preserves_intro_paragraph_under_h1():
    markdown = """# Chính sách giao hàng
Áp dụng cho toàn bộ đơn hàng đặt qua ứng dụng Shop Meal.

## 1. Phạm vi
Giao trong nội thành.
"""
    chunks = chunk_policy(markdown, {"policy_id": "pol_intro", "title": "Chính sách giao hàng"})
    assert len(chunks) == 2
    assert "Áp dụng cho toàn bộ đơn hàng" in chunks[0].text
    assert "Giao trong nội thành" in chunks[1].text


def test_chunk_product_no_price_in_embed_text():
    product = {
        "product_id": "prod-001",
        "name": "Cơm sườn bì chả",
        "category": "RICE",
        "description": "Sườn nướng thơm ngon",
        "price": 55000,
        "status": "AVAILABLE",
    }
    chunks = chunk_product(product)
    assert len(chunks) == 1
    c = chunks[0]
    assert "55000" not in c.text
    assert c.price_snapshot == 55000.0
    assert c.status_snapshot == "AVAILABLE"


def test_registry_fallback_without_db():
    registry = IngestionRegistry(session=None)
    plan = asyncio.run(registry.plan("FAQ", {"faq-1": "hash1", "faq-2": "hash2"}))
    assert plan["add"] == ["faq-1", "faq-2"]
    assert plan["update"] == []
    assert plan["delete"] == []
    assert plan["skip"] == []


# ---------- Fakes cho Pipeline (Incremental + Registry) ----------


class _FakeQdrantClient:
    def __init__(self, indexer):
        self._indexer = indexer

    async def collection_exists(self, collection: str) -> bool:
        return collection in self._indexer.collections

    async def close(self) -> None:
        return None


class _FakeIndexer:
    def __init__(self, alias_name: str = "shop_meal_knowledge"):
        self.alias_name = alias_name
        self.collections: dict[str, dict[str, dict]] = {}
        self.meta: dict[str, dict] = {}
        self.aliases: dict[str, str] = {}
        self.client = _FakeQdrantClient(self)
        self.upsert_calls: list[tuple[str, list[str]]] = []
        self.deleted_calls: list[tuple[str, str, str]] = []

    @staticmethod
    def extract_version(collection_name: str | None) -> str | None:
        return Indexer.extract_version(collection_name)

    async def get_alias_target(self, alias: str | None = None) -> str | None:
        return self.aliases.get(alias or self.alias_name)

    async def next_version(self) -> str:
        nums = []
        prefix = f"{self.alias_name}_v"
        for name in list(self.collections) + list(self.aliases.values()):
            if name.startswith(prefix) and name[len(prefix) :].isdigit():
                nums.append(int(name[len(prefix) :]))
        return f"v{max(nums) + 1}" if nums else "v1"

    async def ensure_collection(self, version: str = "v1", *, exclusive: bool = False) -> str:
        name = f"{self.alias_name}_{version}"
        if exclusive and name in self.collections:
            raise RuntimeError("collection already exists")
        self.collections.setdefault(name, {})
        return name

    async def upsert_meta(self, collection: str, kb_version: str | None = None) -> None:
        self.meta[collection] = {
            "enabled": False,
            "content_type": "META",
            "document_id": "META",
            "embedding_model": "BAAI/bge-m3",
            "embedding_dim": 1024,
            "kb_version": kb_version or self.extract_version(collection) or "v1",
            "built_at": "2026-12-06T00:00:00Z",
        }

    async def get_meta(self, collection: str) -> dict | None:
        return self.meta.get(collection)

    async def copy_points(self, source, target, ids):
        for key in ids:
            self.collections[target][key] = self.collections[source][key].copy()

    async def upsert(
        self,
        collection: str,
        chunks: list,
        batch_size: int = 64,
        *,
        kb_version: str | None = None,
        write_meta: bool = True,
    ) -> int:
        if not chunks:
            return 0
        col = self.collections.setdefault(collection, {})
        for c in chunks:
            col[c.chunk_id] = c.to_dict()
        self.upsert_calls.append((collection, [c.document_id for c in chunks]))
        if write_meta:
            await self.upsert_meta(collection, kb_version)
            return len(chunks) + 1
        return len(chunks)

    async def delete_document(self, collection: str, content_type: str, document_id: str) -> None:
        col = self.collections.get(collection, {})
        for k in [
            k
            for k, v in col.items()
            if v.get("content_type") == content_type and v.get("document_id") == document_id
        ]:
            del col[k]
        self.deleted_calls.append((collection, content_type, document_id))

    async def switch_alias(self, alias: str, collection: str) -> None:
        self.aliases[alias] = collection

    async def count_points(self, collection: str) -> int:
        return len(self.collections.get(collection, {})) + (1 if collection in self.meta else 0)


class _MemoryRegistry:
    def __init__(self):
        self.session = None
        self.docs: dict[tuple[str, str], dict] = {}
        self.runs: list[dict] = []
        self.commits = 0

    async def plan(self, content_type: str, source_hashes: dict[str, str]) -> dict[str, list[str]]:
        existing = {
            sid: doc
            for (ct, sid), doc in self.docs.items()
            if ct == content_type and doc["status"] == "ACTIVE"
        }
        add, update, skip = [], [], []
        for sid, h in source_hashes.items():
            if sid not in existing:
                add.append(sid)
            elif existing[sid]["content_hash"] != h:
                update.append(sid)
            else:
                skip.append(sid)
        delete = [sid for sid in existing if sid not in source_hashes]
        return {"add": add, "update": update, "delete": delete, "skip": skip}

    async def save_document(
        self,
        content_type: str,
        source_id: str,
        content_hash: str,
        chunk_count: int,
        version: str | None = None,
        kb_version: str = "v1",
        *,
        commit: bool = True,
    ) -> None:
        self.docs[(content_type, source_id)] = {
            "content_hash": content_hash,
            "chunk_count": chunk_count,
            "version": version,
            "status": "ACTIVE",
            "kb_version": kb_version,
        }
        if commit:
            self.commits += 1

    async def mark_deleted(self, content_type: str, source_id: str, *, commit: bool = True) -> None:
        if (content_type, source_id) in self.docs:
            self.docs[(content_type, source_id)]["status"] = "DELETED"
        if commit:
            self.commits += 1

    async def commit(self) -> None:
        self.commits += 1

    async def count_active(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for (ct, _), doc in self.docs.items():
            if doc["status"] == "ACTIVE":
                counts[ct] = counts.get(ct, 0) + 1
        return counts

    async def start_run(self, mode: str) -> int:
        run_id = len(self.runs) + 1
        self.runs.append({"id": run_id, "mode": mode, "status": "RUNNING"})
        return run_id

    async def finish_run(
        self, run_id: int, stats: dict[str, int], error: str | None = None
    ) -> None:
        self.runs[run_id - 1].update(
            {
                "status": "FAILED" if error else "COMPLETED",
                "error": error,
                **stats,
            }
        )


class _StaticLoader:
    def __init__(self, items):
        self._items = items

    def load(self):
        return list(self._items)


class _StaticProductLoader:
    def __init__(self, items, error: Exception | None = None):
        self._items = items
        self.last_error = error

    async def load_all(self, page_size: int = 100):
        return [] if self.last_error else list(self._items)


def _settings():
    return SimpleNamespace(
        qdrant_collection="shop_meal_knowledge", embedding_model="BAAI/bge-m3", embedding_dim=1024
    )


# ---------- Tests cho Incremental & Registry trong Pipeline ----------


def test_pipeline_incremental_add_skip_update_delete_and_disabled():
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    settings = _settings()

    faqs = [
        {
            "id": "faq-1",
            "question": "Đặt món thế nào?",
            "answer": "Chọn món rồi thanh toán.",
            "enabled": True,
        },
        {"id": "faq-2", "question": "Có ship không?", "answer": "Có giao hàng.", "enabled": True},
    ]
    policies = [
        {
            "policy_id": "deliv",
            "title": "Chính sách giao hàng",
            "version": "1.0",
            "effective_date": "2026-01-01",
            "enabled": True,
            "content": "## 1. Thời gian\n30 phút.\n\n## 2. Phí ship\n15k.",
        }
    ]
    products = [
        {
            "product_id": "p-1",
            "name": "Cơm gà",
            "category": "RICE",
            "description": "Ngon",
            "price": 45000,
            "status": "AVAILABLE",
        },
    ]

    # Lần 1: ADD toàn bộ vào v1
    res1 = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader(policies),
            product_loader=_StaticProductLoader(products),
        )
    )
    assert (res1["added"], res1["updated"], res1["deleted"], res1["skipped"]) == (4, 0, 0, 0)
    assert indexer.aliases["shop_meal_knowledge"] == "shop_meal_knowledge_v1"
    assert (
        len(indexer.collections["shop_meal_knowledge_v1"]) == 5
    )  # 2 faq + 2 policy chunks + 1 product
    assert reg.runs[-1]["status"] == "COMPLETED"

    # Lần 2: Không có thay đổi -> SKIP hết, không embed/upsert lại
    upsert_before = len(indexer.upsert_calls)
    res2 = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader(policies),
            product_loader=_StaticProductLoader(products),
        )
    )
    assert (res2["added"], res2["updated"], res2["deleted"], res2["skipped"]) == (0, 0, 0, 4)
    assert len(indexer.upsert_calls) == upsert_before

    # Lần 3: faq-1 giữ nguyên, faq-2 sửa, faq-3 mới, policy còn 1 section, p-1 tắt
    faqs_v2 = [
        faqs[0],
        {
            "id": "faq-2",
            "question": "Có ship không?",
            "answer": "Có giao hàng toàn thành phố.",
            "enabled": True,
        },
        {"id": "faq-3", "question": "Mở cửa mấy giờ?", "answer": "8h đến 22h.", "enabled": True},
    ]
    policies_v2 = [
        {
            "policy_id": "deliv",
            "title": "Chính sách giao hàng",
            "version": "1.1",
            "effective_date": "2026-01-01",
            "enabled": True,
            "content": "## 1. Thời gian\n25 phút.",
        }
    ]
    products_v2 = [{**products[0], "enabled": False}]

    res3 = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs_v2),
            policy_loader=_StaticLoader(policies_v2),
            product_loader=_StaticProductLoader(products_v2),
        )
    )
    assert (res3["added"], res3["updated"], res3["deleted"], res3["skipped"]) == (1, 2, 1, 1)
    # Chunk thừa của policy (2 -> 1 chunk) và sản phẩm bị disable đã bị xóa khỏi Qdrant
    assert res3["copied_points"] == 1
    col_points = indexer.collections[indexer.aliases["shop_meal_knowledge"]]
    policy_chunks = [p for p in col_points.values() if p["document_id"] == "deliv"]
    assert len(policy_chunks) == 1
    assert not any(p["document_id"] == "p-1" for p in col_points.values())
    assert reg.docs[("PRODUCT", "p-1")]["status"] == "DELETED"
    assert reg.docs[("FAQ", "faq-3")]["status"] == "ACTIVE"


def test_pipeline_full_creates_new_version_and_verify_reads_active_alias():
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    settings = _settings()

    faqs = [{"id": "faq-1", "question": "Hỏi?", "answer": "Đáp.", "enabled": True}]
    policies = []
    products = []

    res1 = asyncio.run(
        pipeline.run(
            "full",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader(policies),
            product_loader=_StaticProductLoader(products),
        )
    )
    assert res1["collection"] == "shop_meal_knowledge_v1"
    assert indexer.aliases["shop_meal_knowledge"] == "shop_meal_knowledge_v1"

    # Full lần 2 tạo v2 và chuyển alias không downtime (giữ lại v1 để rollback)
    res2 = asyncio.run(
        pipeline.run(
            "full",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader(policies),
            product_loader=_StaticProductLoader(products),
        )
    )
    assert res2["collection"] == "shop_meal_knowledge_v2"
    assert res2["kb_version"] == "v2"
    assert indexer.aliases["shop_meal_knowledge"] == "shop_meal_knowledge_v2"
    assert "shop_meal_knowledge_v1" in indexer.collections
    assert reg.docs[("FAQ", "faq-1")]["kb_version"] == "v2"

    # verify phải kiểm tra đúng collection mà alias đang trỏ tới (v2)
    verify = asyncio.run(pipeline.run("verify", settings=settings, indexer=indexer, registry=reg))
    assert verify["status"] == "ok"
    assert verify["collection"] == "shop_meal_knowledge_v2"
    assert verify["kb_version"] == "v2"
    assert verify["points_count"] == 2  # 1 faq chunk + 1 META
    assert verify["registry_active"] == {"FAQ": 1}


def test_pipeline_skips_run_record_when_managed_by_api(monkeypatch):
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    settings = _settings()
    monkeypatch.setenv("INGESTION_MANAGED_RUN", "1")

    res = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader([{"id": "faq-1", "question": "Q", "answer": "A"}]),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader([]),
        )
    )
    assert res["added"] == 1
    assert reg.runs == []
    assert reg.docs[("FAQ", "faq-1")]["status"] == "ACTIVE"


def test_pipeline_preserves_products_on_loader_error_and_aborts_full():
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    settings = _settings()

    faqs = [{"id": "faq-1", "question": "Q", "answer": "A"}]
    products = [
        {
            "product_id": "p-1",
            "name": "Cơm tấm",
            "category": "RICE",
            "description": "Ngon",
            "price": 40000,
        }
    ]

    asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader(products),
        )
    )

    # Incremental khi Product Service lỗi: KHÔNG xóa p-1 khỏi Qdrant hay registry
    res_inc = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader([], error=RuntimeError("Product Service timeout")),
        )
    )
    assert res_inc["status"] == "error"
    assert res_inc["deleted"] == 0
    assert reg.docs[("PRODUCT", "p-1")]["status"] == "ACTIVE"
    assert any(
        p["document_id"] == "p-1" for p in indexer.collections["shop_meal_knowledge_v1"].values()
    )

    # Full khi Product Service lỗi: abort trước khi đổi alias, ghi nhận run FAILED
    with pytest.raises(RuntimeError, match="full reindex"):
        asyncio.run(
            pipeline.run(
                "full",
                settings=settings,
                indexer=indexer,
                registry=reg,
                faq_loader=_StaticLoader(faqs),
                policy_loader=_StaticLoader([]),
                product_loader=_StaticProductLoader(
                    [], error=RuntimeError("Product Service timeout")
                ),
            )
        )
    assert indexer.aliases["shop_meal_knowledge"] == "shop_meal_knowledge_v1"
    assert reg.runs[-1]["status"] == "FAILED"


def test_pipeline_repopulates_qdrant_if_collection_missing_but_registry_has_active_docs():
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    settings = _settings()

    faqs = [{"id": "faq-1", "question": "Q", "answer": "A"}]
    asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader([]),
        )
    )

    # Giả lập Qdrant bị reset sạch nhưng MySQL registry vẫn còn bản ghi ACTIVE
    indexer.collections.clear()
    indexer.aliases.clear()
    indexer.meta.clear()

    res = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader(faqs),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader([]),
        )
    )
    assert res["skipped"] == 1
    assert res["total_chunks_indexed"] == 1
    assert indexer.aliases["shop_meal_knowledge"] == "shop_meal_knowledge_v1"
    assert len(indexer.collections["shop_meal_knowledge_v1"]) == 1


def test_registry_utcnow_is_naive_utc():
    dt = _utcnow()
    assert dt.tzinfo is None


def test_cleaner_and_chunk_document():
    raw = {
        "document_id": "guide-01",
        "title": "<b>Hướng dẫn đặt tiệc</b>",
        "version": "1.2",
        "category": "guide",
        "enabled": "true",
        "content": "## Bước 1\nChọn gói tiệc.\n\n## Bước 2\nXác nhận cọc.",
    }
    cleaned = clean_record(raw)
    assert cleaned is not None
    assert cleaned["title"] == "Hướng dẫn đặt tiệc"
    assert cleaned["category"] == "GUIDE"
    assert cleaned["enabled"] is True

    chunks = chunk_document(cleaned["content"], cleaned)
    assert len(chunks) == 2
    assert chunks[0].content_type == "DOCUMENT"
    assert chunks[0].document_id == "guide-01"
    assert chunks[0].category == "GUIDE"
    assert "Bước 1" in chunks[0].text
    assert "effective_date" not in chunks[0].to_dict()

    assert clean_record({"document_id": "doc-empty", "content": "   "}) is None


def test_chunk_policy_splits_long_sections_with_overlap():
    long_body = " ".join(f"w{i}" for i in range(420))
    markdown = f"## Mục dài\n{long_body}"
    chunks = chunk_policy(
        markdown, {"policy_id": "long-pol", "title": "Chính sách dài", "version": "1.0"}
    )
    assert len(chunks) == 2
    assert chunks[0].chunk_index == 0
    assert chunks[1].chunk_index == 1
    assert "w0" in chunks[0].text
    assert "w419" in chunks[1].text
    assert "w340" in chunks[0].text and "w340" in chunks[1].text


def test_pipeline_includes_documents_in_incremental_and_delete():
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    settings = _settings()

    docs = [
        {
            "document_id": "doc-1",
            "title": "Giới thiệu Shop Meal",
            "version": "1.0",
            "category": "INTRO",
            "enabled": True,
            "content": "## Giới thiệu\nShop Meal phục vụ cơm văn phòng.",
        }
    ]
    res1 = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader([]),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader([]),
            document_loader=_StaticLoader(docs),
        )
    )
    assert res1["added"] == 1
    assert res1["document_documents"] == 1
    assert reg.docs[("DOCUMENT", "doc-1")]["status"] == "ACTIVE"

    res2 = asyncio.run(
        pipeline.run(
            "incremental",
            settings=settings,
            indexer=indexer,
            registry=reg,
            faq_loader=_StaticLoader([]),
            policy_loader=_StaticLoader([]),
            product_loader=_StaticProductLoader([]),
            document_loader=_StaticLoader([{**docs[0], "enabled": False}]),
        )
    )
    assert res2["deleted"] == 1
    assert reg.docs[("DOCUMENT", "doc-1")]["status"] == "DELETED"
    assert indexer.collections[indexer.aliases["shop_meal_knowledge"]] == {}


def test_golden_set_is_valid_and_faq_policy_doc_ids_exist():
    import json

    golden_path = _REPO_ROOT / "mb_02_embedding" / "eval" / "golden_set.jsonl"
    raw_lines = golden_path.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in raw_lines if line.strip()]
    assert len(rows) == 60
    assert len({r["id"] for r in rows}) == 60

    faq_ids = {str(r["id"]) for r in FAQLoader().load()}
    policy_ids = {str(r["policy_id"]) for r in PolicyLoader().load()}
    kb_ids = faq_ids | policy_ids
    for row in rows:
        if row["expected_intent"] == "FAQ_POLICY" and row.get("expected_doc_ids"):
            for doc_id in row["expected_doc_ids"]:
                assert doc_id in kb_ids, f"{row['id']} tham chiếu doc_id không tồn tại: {doc_id}"


def test_real_product_loader_reads_food_json():
    loader = ProductLoader()
    records = asyncio.run(loader.load_all())
    assert loader.last_error is None
    assert len(records) == 160
    assert records[0]["product_id"]
    assert records[0]["name"]


async def test_real_sqlite_registry_and_inmemory_qdrant_pipeline():
    pytest.importorskip("aiosqlite")
    from pydantic import SecretStr
    from qdrant_client import AsyncQdrantClient
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from mb_01_api.app.db.base import Base
    from mb_01_api.app.db.models.ingestion import IngestionDocument, IngestionRun

    class _FakeEmbedder:
        supports_sparse = True

        def embed_documents(self, texts: list[str]):
            return [
                SimpleNamespace(
                    dense=[0.25, 0.25, 0.25, 0.25],
                    has_sparse=True,
                    sparse_indices=[1],
                    sparse_values=[1.0],
                )
                for _ in texts
            ]

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False, class_=AsyncSession)
    qdrant = AsyncQdrantClient(":memory:")
    settings = SimpleNamespace(
        qdrant_url="http://localhost:6333",
        qdrant_api_key=SecretStr(""),
        qdrant_collection="shop_meal_knowledge",
        embedding_model="BAAI/bge-m3",
        embedding_dim=4,
        embedding_device="cpu",
    )
    indexer = Indexer(settings=settings, client=qdrant, embedder=_FakeEmbedder())

    faqs = [{"id": "faq-1", "question": "Đặt món?", "answer": "Chọn món rồi xác nhận."}]
    policies = [
        {
            "policy_id": "pol-1",
            "title": "Chính sách",
            "version": "1.0",
            "effective_date": "2026-01-01",
            "enabled": True,
            "content": "## 1. Quy định\nNội dung quy định.",
        }
    ]
    products = [
        {
            "product_id": "SM-1",
            "name": "Cơm gà",
            "category": "RICE",
            "description": "Gà giòn",
            "price": 45000,
            "status": "AVAILABLE",
        }
    ]

    try:
        async with session_factory() as session:
            reg = IngestionRegistry(session=session)
            res1 = await pipeline.run(
                "incremental",
                settings=settings,
                indexer=indexer,
                registry=reg,
                faq_loader=_StaticLoader(faqs),
                policy_loader=_StaticLoader(policies),
                product_loader=_StaticProductLoader(products),
                document_loader=_StaticLoader([]),
            )
            assert (res1["added"], res1["updated"], res1["deleted"], res1["skipped"]) == (
                3,
                0,
                0,
                0,
            )

            res2 = await pipeline.run(
                "incremental",
                settings=settings,
                indexer=indexer,
                registry=reg,
                faq_loader=_StaticLoader(faqs),
                policy_loader=_StaticLoader(policies),
                product_loader=_StaticProductLoader(products),
                document_loader=_StaticLoader([]),
            )
            assert (res2["added"], res2["updated"], res2["deleted"], res2["skipped"]) == (
                0,
                0,
                0,
                3,
            )

            res3 = await pipeline.run(
                "incremental",
                settings=settings,
                indexer=indexer,
                registry=reg,
                faq_loader=_StaticLoader(
                    [{"id": "faq-1", "question": "Đặt món?", "answer": "Chọn món và thanh toán."}]
                ),
                policy_loader=_StaticLoader([{**policies[0], "enabled": False}]),
                product_loader=_StaticProductLoader(products),
                document_loader=_StaticLoader(
                    [
                        {
                            "document_id": "doc-1",
                            "title": "Hướng dẫn",
                            "version": "1.0",
                            "category": "GUIDE",
                            "enabled": True,
                            "content": "## Bước 1\nĐăng nhập.",
                        }
                    ]
                ),
            )
            assert (res3["added"], res3["updated"], res3["deleted"], res3["skipped"]) == (
                1,
                1,
                1,
                1,
            )

            res_full = await pipeline.run(
                "full",
                settings=settings,
                indexer=indexer,
                registry=reg,
                faq_loader=_StaticLoader(
                    [{"id": "faq-1", "question": "Đặt món?", "answer": "Chọn món và thanh toán."}]
                ),
                policy_loader=_StaticLoader([]),
                product_loader=_StaticProductLoader(products),
                document_loader=_StaticLoader(
                    [
                        {
                            "document_id": "doc-1",
                            "title": "Hướng dẫn",
                            "version": "1.0",
                            "category": "GUIDE",
                            "enabled": True,
                            "content": "## Bước 1\nĐăng nhập.",
                        }
                    ]
                ),
            )
            assert res_full["collection"] == "shop_meal_knowledge_v3"

            verify = await pipeline.run("verify", settings=settings, indexer=indexer, registry=reg)
            assert verify["status"] == "ok"
            assert verify["collection"] == "shop_meal_knowledge_v3"
            assert verify["kb_version"] == "v3"
            assert verify["registry_active"] == {"DOCUMENT": 1, "FAQ": 1, "PRODUCT": 1}

            runs = (await session.execute(select(IngestionRun))).scalars().all()
            docs = (await session.execute(select(IngestionDocument))).scalars().all()
            assert len(runs) == 4
            assert all(r.status == "COMPLETED" for r in runs)
            by_id = {(d.content_type, d.source_id): d for d in docs}
            assert by_id[("POLICY", "pol-1")].status == "DELETED"
            assert by_id[("FAQ", "faq-1")].kb_version == "v3"
    finally:
        await qdrant.close()
        await engine.dispose()


@pytest.mark.parametrize("mode", ["incremental", "full"])
async def test_bad_record_preserves_last_good_version(mode):
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    faq = {"id": "f", "question": "Q", "answer": "A"}
    options = dict(
        settings=_settings(),
        indexer=indexer,
        registry=reg,
        policy_loader=_StaticLoader([]),
        document_loader=_StaticLoader([]),
        product_loader=_StaticProductLoader([]),
    )
    original = await pipeline.run("full", faq_loader=_StaticLoader([faq]), **options)
    with pytest.raises(ValueError, match="không hợp lệ"):
        await pipeline.run(mode, faq_loader=_StaticLoader([{**faq, "answer": ""}]), **options)
    assert reg.runs[-1]["status"] == "FAILED"
    assert reg.docs[("FAQ", "f")]["status"] == "ACTIVE"
    assert await indexer.get_alias_target() == original["collection"]
    assert len(indexer.collections[original["collection"]]) == 1


@pytest.mark.parametrize("loader", [FAQLoader, PolicyLoader, DocumentLoader])
def test_missing_source_does_not_look_like_intentional_deletion(tmp_path, loader):
    with pytest.raises(FileNotFoundError):
        loader(tmp_path / "missing").load()


@pytest.mark.parametrize("invalid", ["{", "{}", "[1]"])
def test_faq_partial_read_fails_closed(tmp_path, invalid):
    (tmp_path / "a.json").write_text('[{"id":"foo","question":"Q","answer":"A"}]', encoding="utf8")
    (tmp_path / "b.json").write_text(invalid, encoding="utf8")
    with pytest.raises(ValueError):
        FAQLoader(tmp_path).load()


@pytest.mark.parametrize("mode", ["incremental", "full"])
@pytest.mark.parametrize("failure", ["partial_write", "missing_chunk"])
async def test_staging_failure_keeps_alias_and_registry(mode, failure, monkeypatch):
    indexer = _FakeIndexer()
    reg = _MemoryRegistry()
    old = [{"id": str(i), "question": "Q", "answer": "A"} for i in range(3)]
    options = dict(
        settings=_settings(),
        indexer=indexer,
        registry=reg,
        policy_loader=_StaticLoader([]),
        document_loader=_StaticLoader([]),
        product_loader=_StaticProductLoader([]),
    )
    result = await pipeline.run("full", faq_loader=_StaticLoader(old), **options)
    original = result["collection"]
    snapshot = dict(indexer.collections[original])
    previous_docs = {k: v.copy() for k, v in reg.docs.items()}
    real_write = indexer.upsert

    async def partial_write(collection, chunks, **kw):
        count = await real_write(collection, chunks[:1], **kw)
        if failure == "partial_write":
            raise RuntimeError("write interrupted")
        return count

    monkeypatch.setattr(indexer, "upsert", partial_write)
    updated = [{**item, "answer": "B"} for item in old[:2]]
    with pytest.raises(RuntimeError, match="write interrupted|điểm"):
        await pipeline.run(mode, faq_loader=_StaticLoader(updated), **options)
    assert await indexer.get_alias_target() == original
    assert indexer.collections[original] == snapshot
    assert reg.docs == previous_docs
    assert reg.runs[-1]["status"] == "FAILED"
    monkeypatch.setattr(indexer, "upsert", real_write)
    retry = await pipeline.run(mode, faq_loader=_StaticLoader(updated), **options)
    assert len(indexer.collections[retry["collection"]]) == 2
    assert reg.docs[("FAQ", "2")]["status"] == "DELETED"


async def test_database_commit_failure_restores_alias_and_active_registry(monkeypatch):
    pytest.importorskip("aiosqlite")
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from mb_01_api.app.db.base import Base
    from mb_01_api.app.db.models.ingestion import IngestionDocument

    indexer = _FakeIndexer()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            registry = IngestionRegistry(session)
            opts = dict(
                settings=_settings(),
                indexer=indexer,
                registry=registry,
                policy_loader=_StaticLoader([]),
                document_loader=_StaticLoader([]),
                product_loader=_StaticProductLoader([]),
            )
            faq = {"id": "one", "question": "Q", "answer": "A"}
            original = await pipeline.run("full", faq_loader=_StaticLoader([faq]), **opts)
            old_hash = await session.scalar(select(IngestionDocument.content_hash))

            async def fail():
                assert await indexer.get_alias_target() != original["collection"]
                raise RuntimeError("commit failed")

            monkeypatch.setattr(registry, "commit", fail)
            with pytest.raises(RuntimeError, match="commit failed"):
                await pipeline.run(
                    "incremental", faq_loader=_StaticLoader([{**faq, "answer": "B"}]), **opts
                )
            assert await indexer.get_alias_target() == original["collection"]
            assert await session.scalar(select(IngestionDocument.content_hash)) == old_hash
    finally:
        await engine.dispose()
