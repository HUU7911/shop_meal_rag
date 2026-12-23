"""Ghi vào Qdrant (Indexer).

- Tạo collection `shop_meal_knowledge_v{N}` (named vectors `dense` + `sparse`) và payload index
  theo `payload.INDEXED_FIELDS`; ghi metadata (embedding_model, dim, kb_version, built_at).
- Upsert theo batch với id từ `payload.point_id`.
- Tạo collection mới, kiểm tra số lượng, đổi alias `QDRANT_COLLECTION` -> giữ bản cũ để rollback.
- Xóa: theo filter (content_type, document_id) khi nguồn bị xóa/disable.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import TYPE_CHECKING

from qdrant_client import AsyncQdrantClient, models

from mb_01_api.app.core.config import Settings, get_settings
from mb_01_api.app.core.errors import VectorDatabaseError

from .payload import INDEXED_FIELDS, ChunkPayload, now_iso, point_id

if TYPE_CHECKING:
    from mb_02_embedding.app.embedding.embedding_service import EmbeddingService

log = logging.getLogger("app.ingestion.indexer")

_SCHEMA_MAP = {
    "keyword": models.PayloadSchemaType.KEYWORD,
    "bool": models.PayloadSchemaType.BOOL,
    "datetime": models.PayloadSchemaType.DATETIME,
}


class Indexer:
    def __init__(
        self,
        settings: Settings | None = None,
        client: AsyncQdrantClient | None = None,
        embedder: EmbeddingService | None = None,
    ):
        self.s = settings or get_settings()
        api_key = self.s.qdrant_api_key.get_secret_value() or None
        self.client = client or AsyncQdrantClient(url=self.s.qdrant_url, api_key=api_key)
        self.embedder = embedder

    def _get_embedder(self) -> EmbeddingService:
        if self.embedder is None:
            from mb_02_embedding.app.embedding.embedding_service import EmbeddingService

            self.embedder = EmbeddingService(
                self.s.embedding_model, self.s.embedding_dim, self.s.embedding_device,
                lexical=getattr(self.s, "hybrid_enabled", False),
            )
        return self.embedder

    @staticmethod
    def extract_version(collection_name: str | None) -> str | None:
        if not collection_name:
            return None
        match = re.search(r"_v(\d+)$", collection_name)
        return f"v{match.group(1)}" if match else None

    async def get_alias_target(self, alias: str | None = None) -> str | None:
        """Trả về tên collection thật mà alias đang trỏ tới (hoặc None nếu chưa có)."""
        target_alias = alias or self.s.qdrant_collection
        aliases = {
            a.alias_name: a.collection_name for a in (await self.client.get_aliases()).aliases
        }
        return aliases.get(target_alias)

    async def next_version(self) -> str:
        """Tính version tiếp theo (v1, v2, ...) dựa trên các collection hiện có."""
        pattern = re.compile(rf"^{re.escape(self.s.qdrant_collection)}_v(\d+)$")
        versions: list[int] = []
        collections = await self.client.get_collections()
        for col in getattr(collections, "collections", []):
            if m := pattern.match(col.name):
                versions.append(int(m.group(1)))
        if alias_target := await self.get_alias_target():
            if m := pattern.match(alias_target):
                versions.append(int(m.group(1)))
        return f"v{max(versions) + 1}" if versions else "v1"

    def _meta_point(self, kb_version: str) -> models.PointStruct:
        meta_vec = [1.0] + [0.0] * (self.s.embedding_dim - 1)
        return models.PointStruct(
            id=point_id("META", "kb", 0),
            vector={"dense": meta_vec},
            payload={
                "enabled": False,
                "content_type": "META",
                "document_id": "META",
                "embedding_model": self.s.embedding_model,
                "embedding_dim": self.s.embedding_dim,
                "kb_version": kb_version,
                "built_at": now_iso(),
            },
        )

    async def upsert_meta(self, collection: str, kb_version: str | None = None) -> None:
        """Ghi điểm META của collection (dùng khi collection mới chưa có chunk)."""
        ver = kb_version or self.extract_version(collection) or "v1"
        await self.client.upsert(
            collection_name=collection, points=[self._meta_point(ver)], wait=True
        )

    async def get_meta(self, collection: str) -> dict | None:
        """Đọc metadata từ điểm META của collection (nếu tồn tại)."""
        try:
            pts = await self.client.retrieve(
                collection_name=collection,
                ids=[point_id("META", "kb", 0)],
                with_payload=True,
                with_vectors=False,
            )
        except Exception:
            return None
        return dict(pts[0].payload or {}) if pts else None

    async def ensure_collection(self, version: str = "v1", *, exclusive: bool = False) -> str:
        """Đảm bảo collection tồn tại, có đủ named vectors và payload index."""
        collection_name = f"{self.s.qdrant_collection}_{version}"
        try:
            exists = await self.client.collection_exists(collection_name)
            if exists and exclusive:
                raise RuntimeError(f"Collection {collection_name} đã tồn tại")
            if not exists:
                log.info("Tạo mới collection Qdrant: %s", collection_name)
                sparse_cfg = (
                    models.SparseVectorParams() if self._get_embedder().supports_sparse else None
                )
                await self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config={
                        "dense": models.VectorParams(
                            size=self.s.embedding_dim, distance=models.Distance.COSINE
                        )
                    },
                    sparse_vectors_config={"sparse": sparse_cfg} if sparse_cfg else None,
                )
                for field, kind in INDEXED_FIELDS.items():
                    await self.client.create_payload_index(
                        collection_name=collection_name,
                        field_name=field,
                        field_schema=_SCHEMA_MAP[kind],
                    )
            return collection_name
        except Exception as exc:
            log.error("Lỗi ensure_collection '%s': %s", collection_name, exc, exc_info=True)
            raise VectorDatabaseError(
                f"Không thể khởi tạo collection '{collection_name}': {exc}"
            ) from exc

    async def copy_points(
        self, source: str, target: str, ids: list[str], batch_size: int = 64
    ) -> None:
        """Copy unchanged named vectors, including sparse values, to a fresh collection."""
        for start in range(0, len(ids), batch_size):
            batch = ids[start : start + batch_size]
            records = await self.client.retrieve(
                collection_name=source, ids=batch, with_payload=True, with_vectors=True
            )
            if len(records) != len(batch):
                raise VectorDatabaseError(f"Thiếu dữ liệu trong {source}. Cần chạy full reindex.")
            points = []
            for record in records:
                if not record.payload or not record.vector:
                    raise VectorDatabaseError(f"Điểm {record.id} thiếu dữ liệu trong {source}")
                points.append(
                    models.PointStruct(id=record.id, vector=record.vector, payload=record.payload)
                )
            await self.client.upsert(collection_name=target, points=points, wait=True)

    async def upsert(
        self,
        collection: str,
        chunks: list[ChunkPayload],
        batch_size: int = 64,
        *,
        kb_version: str | None = None,
        write_meta: bool = True,
    ) -> int:
        """Embed và upsert danh sách chunks vào Qdrant."""
        if not chunks:
            return 0

        embedder = self._get_embedder()
        texts_to_embed = [c.embed_text or c.text for c in chunks]

        log.info("Bắt đầu sinh embedding cho %d chunks...", len(chunks))
        encoded_list = await asyncio.to_thread(embedder.embed_documents, texts_to_embed)

        points = []
        for chunk, enc in zip(chunks, encoded_list, strict=True):
            vector: dict = {"dense": enc.dense}
            if enc.has_sparse:
                vector["sparse"] = models.SparseVector(
                    indices=enc.sparse_indices, values=enc.sparse_values
                )
            points.append(
                models.PointStruct(id=chunk.chunk_id, vector=vector, payload=chunk.to_dict())
            )

        if write_meta:
            # Điểm META của collection (enabled=false để không bao giờ bị retrieve)
            ver = kb_version or self.extract_version(collection) or "v1"
            points.append(self._meta_point(ver))

        # Đẩy theo batch
        total_upserted = 0
        for i in range(0, len(points), batch_size):
            batch = points[i : i + batch_size]
            await self.client.upsert(collection_name=collection, points=batch, wait=True)
            total_upserted += len(batch)

        log.info("Upsert thành công %d điểm vào collection '%s'", total_upserted, collection)
        return total_upserted

    async def delete_document(self, collection: str, content_type: str, document_id: str) -> None:
        """Xóa toàn bộ các chunk của một tài liệu dựa vào content_type và document_id."""
        flt = models.Filter(
            must=[
                models.FieldCondition(
                    key="content_type", match=models.MatchValue(value=content_type)
                ),
                models.FieldCondition(
                    key="document_id", match=models.MatchValue(value=document_id)
                ),
            ]
        )
        await self.client.delete(
            collection_name=collection, points_selector=models.FilterSelector(filter=flt), wait=True
        )
        log.info("Đã xóa document '%s' (type=%s) khỏi '%s'", document_id, content_type, collection)

    async def switch_alias(self, alias: str, collection: str | None) -> None:
        """Đổi alias sang collection mới sau khi reindex hoàn tất (zero downtime)."""
        aliases = {a.alias_name for a in (await self.client.get_aliases()).aliases}
        ops: list[models.DeleteAliasOperation | models.CreateAliasOperation] = []
        if alias in aliases:
            ops.append(
                models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=alias))
            )
        if collection is not None:
            ops.append(
                models.CreateAliasOperation(
                    create_alias=models.CreateAlias(collection_name=collection, alias_name=alias)
                )
            )
        await self.client.update_collection_aliases(change_aliases_operations=ops)
        log.info("Đã trỏ alias '%s' -> '%s'", alias, collection)

    async def count_points(self, collection: str) -> int:
        """Đếm số point hiện có trong collection."""
        res = await self.client.count(collection_name=collection)
        return res.count
