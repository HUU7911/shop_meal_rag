"""Chạy ingestion: load -> clean -> plan (registry) -> chunk -> embed -> upsert -> switch alias.
Nạp lại không tạo dữ liệu trùng. Không xuất bản dữ liệu nếu nguồn không đầy đủ.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from mb_01_api.app.core.config import Settings, get_settings
from mb_01_api.app.db.session import create_engine_and_sessionmaker

from .chunking import chunk_document, chunk_faq, chunk_policy, chunk_product
from .cleaner import clean_record
from .indexing import Indexer
from .loaders.document_loader import DocumentLoader
from .loaders.faq_loader import FAQLoader
from .loaders.policy_loader import PolicyLoader
from .loaders.product_loader import ProductLoader
from .payload import ChunkPayload, ContentType, content_hash
from .registry import IngestionRegistry

log = logging.getLogger("app.ingestion.pipeline")


@dataclass
class _PreparedDoc:
    content_type: str
    source_id: str
    doc_hash: str
    version: str | None
    chunks: list[ChunkPayload]


@asynccontextmanager
async def _open_registry(provided: IngestionRegistry | None):
    if provided is not None:
        yield provided, provided.session
        return

    # Publishing without a writable registry would make future incremental plans stale.
    engine, session_factory = create_engine_and_sessionmaker()
    try:
        async with session_factory() as session:
            yield IngestionRegistry(session=session), session
    finally:
        await engine.dispose()


def _document_hash(chunks: list[ChunkPayload]) -> str:
    canonical = []
    for chunk in chunks:
        payload = chunk.to_dict()
        payload.pop("updated_at", None)
        canonical.append({"payload": payload, "embed_text": chunk.embed_text})
    return content_hash(json.dumps(canonical, ensure_ascii=False, sort_keys=True))


def _prepare_records(
    raw_records: list[dict],
    *,
    content_type: ContentType,
    id_field: str,
    chunker: Callable[[dict], list[ChunkPayload]],
) -> tuple[dict[str, _PreparedDoc], int]:
    active: dict[str, _PreparedDoc] = {}
    errors = 0
    seen = set()
    for record in raw_records:
        try:
            if not isinstance(record, dict) or record.get(id_field) is None:
                errors += 1
                continue
            cleaned = clean_record(record)
            if not cleaned:
                errors += 1
                continue
            source_id = str(cleaned[id_field])
            if source_id in seen:
                log.error("Trùng source_id '%s' (%s)", source_id, content_type)
                errors += 1
                continue
            seen.add(source_id)
            if not cleaned.get("enabled", True):
                continue
            chunks = chunker(cleaned)
            if not chunks:
                log.warning(
                    "Tài liệu %s (%s) không tạo được chunk nào, bỏ qua", source_id, content_type
                )
                errors += 1
                continue
            version = str(cleaned["version"]) if cleaned.get("version") is not None else None
            active[source_id] = _PreparedDoc(
                content_type=content_type.value,
                source_id=source_id,
                doc_hash=_document_hash(chunks),
                version=version,
                chunks=chunks,
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("Lỗi xử lý bản ghi %s: %s", content_type, exc, exc_info=True)
            errors += 1
    return active, errors


async def _run_verify(
    indexer: Indexer, registry: IngestionRegistry, settings: Settings
) -> dict[str, Any]:
    active_alias = await indexer.get_alias_target()
    if active_alias is None:
        return {"status": "error", "message": "Chưa có alias Qdrant đang hoạt động"}
    collection = active_alias
    try:
        count = await indexer.count_points(collection)
        meta = await indexer.get_meta(collection)
        if not meta:
            raise RuntimeError("Thiếu metadata của collection hiện tại")
        registry_active = await registry.count_active()
        return {
            "status": "ok",
            "collection": collection,
            "points_count": count,
            "alias": settings.qdrant_collection,
            "alias_target": active_alias,
            "kb_version": (meta or {}).get("kb_version") or indexer.extract_version(collection),
            "embedding_model": (meta or {}).get("embedding_model"),
            "embedding_dim": (meta or {}).get("embedding_dim"),
            "built_at": (meta or {}).get("built_at"),
            "registry_active": registry_active,
        }
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "collection": collection, "message": str(exc)}


async def run(
    mode: str = "incremental",
    *,
    settings: Settings | None = None,
    indexer: Indexer | None = None,
    registry: IngestionRegistry | None = None,
    faq_loader: FAQLoader | None = None,
    policy_loader: PolicyLoader | None = None,
    product_loader: ProductLoader | None = None,
    document_loader: DocumentLoader | None = None,
    record_run: bool | None = None,
) -> dict[str, Any]:
    if mode not in {"full", "incremental", "verify"}:
        raise ValueError(f"Mode không hợp lệ: {mode}")

    settings = settings or get_settings()
    owns_indexer = indexer is None
    owns_product_loader = product_loader is None

    if record_run is None:
        should_record_run = os.environ.get("INGESTION_MANAGED_RUN", "").lower() not in {
            "1",
            "true",
            "yes",
        }
    else:
        should_record_run = record_run

    async with _open_registry(registry) as (reg, session):
        if mode == "verify":
            indexer = indexer or Indexer(settings=settings)
            try:
                return await _run_verify(indexer, reg, settings)
            finally:
                if owns_indexer and hasattr(indexer.client, "close"):
                    await indexer.client.close()

        run_id = await reg.start_run(mode) if should_record_run else None
        stats = {"added": 0, "updated": 0, "deleted": 0, "skipped": 0}
        indexer = indexer or Indexer(settings=settings)
        product_loader = product_loader or ProductLoader()

        try:
            # 1. Load raw records
            log.info("Bắt đầu nạp dữ liệu (mode=%s)...", mode)
            faq_raw = await asyncio.to_thread((faq_loader or FAQLoader()).load)
            policy_raw = await asyncio.to_thread((policy_loader or PolicyLoader()).load)
            document_raw = await asyncio.to_thread((document_loader or DocumentLoader()).load)
            product_raw = await product_loader.load_all()
            product_error = getattr(product_loader, "last_error", None)

            if product_error is not None:
                if mode == "full":
                    raise RuntimeError(
                        "Không thể nạp sản phẩm khi chạy full reindex"
                    ) from product_error
                # A partial snapshot must never be published as an authoritative collection.
                error = "Thiếu dữ liệu sản phẩm. Giữ nguyên phiên bản hiện tại."
                log.error(error)
                if should_record_run and run_id is not None:
                    await reg.finish_run(run_id, stats, error=error)
                return {"status": "error", "mode": mode, "message": error, **stats}

            # 2. Clean, normalize & prepare chunks + document hashes
            faq_docs, faq_errors = _prepare_records(
                faq_raw, content_type=ContentType.FAQ, id_field="id", chunker=chunk_faq
            )
            policy_docs, policy_errors = _prepare_records(
                policy_raw,
                content_type=ContentType.POLICY,
                id_field="policy_id",
                chunker=lambda rec: chunk_policy(rec["content"], rec),
            )
            document_docs, document_errors = _prepare_records(
                document_raw,
                content_type=ContentType.DOCUMENT,
                id_field="document_id",
                chunker=lambda rec: chunk_document(rec["content"], rec),
            )
            product_docs, product_errors = _prepare_records(
                product_raw,
                content_type=ContentType.PRODUCT,
                id_field="product_id",
                chunker=chunk_product,
            )
            invalid = faq_errors + policy_errors + document_errors + product_errors
            if invalid:
                raise ValueError(
                    f"Có {invalid} bản ghi không hợp lệ. Dừng trước khi cập nhật Qdrant."
                )

            # A missing ID means deletion only after validating the entire snapshot.
            sources = [
                (ContentType.FAQ.value, faq_docs),
                (ContentType.POLICY.value, policy_docs),
                (ContentType.DOCUMENT.value, document_docs),
                (ContentType.PRODUCT.value, product_docs),
            ]
            active = await indexer.get_alias_target()
            if active and not await indexer.client.collection_exists(active):
                active = None
            reuse_vectors = mode == "incremental" and active is not None
            if reuse_vectors and active:
                meta = await indexer.get_meta(active)
                if (
                    not meta
                    or meta.get("embedding_model") != settings.embedding_model
                    or (meta.get("embedding_dim") != settings.embedding_dim)
                ):
                    raise ValueError("Embedding không khớp. Hãy chạy ingestion full.")
            docs_to_save: list[_PreparedDoc] = []
            chunks_to_upsert: list[ChunkPayload] = []
            copy_ids: list[str] = []
            docs_to_delete: list[tuple[str, str]] = []
            for content_type, doc_map in sources:
                plan = await reg.plan(content_type, {sid: d.doc_hash for sid, d in doc_map.items()})
                stats["added"] += len(plan["add"])
                stats["updated"] += len(plan["update"])
                stats["deleted"] += len(plan["delete"])
                stats["skipped"] += len(plan["skip"])
                docs_to_delete.extend((content_type, sid) for sid in plan["delete"])
                docs_to_save.extend(doc_map.values())
                unchanged = set(plan["skip"]) if reuse_vectors else set()
                for sid, doc in doc_map.items():
                    if sid in unchanged:
                        copy_ids.extend(chunk.chunk_id for chunk in doc.chunks)
                    else:
                        chunks_to_upsert.extend(doc.chunks)

            publish = not reuse_vectors or bool(chunks_to_upsert or docs_to_delete)
            if publish:
                kb_version = await indexer.next_version()
                target_collection = await indexer.ensure_collection(kb_version, exclusive=True)
            else:
                assert active is not None
                target_collection = active
                kb_version = indexer.extract_version(active) or "v1"
                docs_to_save.clear()

            log.info(
                "Ingestion %s %s add=%d update=%d delete=%d skip=%d chunks=%d",
                mode,
                target_collection,
                stats["added"],
                stats["updated"],
                stats["deleted"],
                stats["skipped"],
                len(chunks_to_upsert),
            )

            # Build a complete collection off the read path. Stable IDs let us copy
            # unchanged vectors without embedding again. Old or disabled chunks are omitted.
            upserted_count = 0
            if publish:
                if copy_ids:
                    assert active is not None
                    await indexer.copy_points(active, target_collection, copy_ids)
                if chunks_to_upsert:
                    upserted_count = await indexer.upsert(
                        target_collection, chunks_to_upsert, kb_version=kb_version
                    )
                else:
                    await indexer.upsert_meta(target_collection, kb_version)
                    upserted_count = 1
                expected = len(copy_ids) + len(chunks_to_upsert) + 1  # include META
                actual = await indexer.count_points(target_collection)
                if actual != expected:
                    raise RuntimeError(
                        f"Collection {target_collection} có {actual}/{expected} điểm"
                    )

            # Flush SQL constraints before publishing. Keep the previous collection for rollback.
            for content_type, sid in docs_to_delete:
                await reg.mark_deleted(content_type, sid, commit=False)
            for doc in docs_to_save:
                await reg.save_document(
                    doc.content_type,
                    doc.source_id,
                    doc.doc_hash,
                    len(doc.chunks),
                    version=doc.version,
                    kb_version=kb_version,
                    commit=False,
                )
            if session is not None:
                await session.flush()
            if publish:
                if await indexer.get_alias_target() != active:
                    raise RuntimeError("Phiên bản Qdrant đã thay đổi trong khi nạp dữ liệu")
            try:
                if publish:
                    await indexer.switch_alias(settings.qdrant_collection, target_collection)
                await reg.commit()
            except Exception:
                if publish and await indexer.get_alias_target() == target_collection:
                    await indexer.switch_alias(settings.qdrant_collection, active)
                raise

            if should_record_run and run_id is not None:
                await reg.finish_run(run_id, stats)

            result = {
                "status": "success",
                "mode": mode,
                "collection": target_collection,
                "alias": settings.qdrant_collection,
                "kb_version": kb_version,
                **stats,
                "faq_documents": len(faq_docs),
                "policy_documents": len(policy_docs),
                "document_documents": len(document_docs),
                "product_documents": len(product_docs),
                "skipped_invalid_records": invalid,
                "copied_points": len(copy_ids) if publish else 0,
                "total_chunks_indexed": len(chunks_to_upsert),
                "total_points_upserted": upserted_count + (len(copy_ids) if publish else 0),
            }
            log.info("Ingestion hoàn thành: %s", result)
            return result
        except Exception as exc:
            if session is not None:
                try:
                    await session.rollback()
                except Exception:  # noqa: BLE001
                    log.exception("Không rollback được DB session sau lỗi ingestion")
            if should_record_run and run_id is not None:
                try:
                    await reg.finish_run(run_id, stats, error=f"{type(exc).__name__}: {exc}")
                except Exception:  # noqa: BLE001
                    log.exception("Không ghi được trạng thái FAILED cho ingestion run %s", run_id)
            raise
        finally:
            if owns_product_loader and hasattr(product_loader.client, "aclose"):
                await product_loader.client.aclose()
            if owns_indexer and hasattr(indexer.client, "close"):
                await indexer.client.close()
