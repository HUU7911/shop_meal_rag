"""Chạy ingestion: load -> clean -> plan (registry) -> chunk -> embed -> upsert -> switch alias.
Idempotent: chạy lại nhiều lần không tạo dữ liệu trùng. Một tài liệu lỗi không làm hỏng cả job.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from app.core.config import Settings, get_settings
except ImportError:
    _MB01_DIR = Path(__file__).resolve().parents[3] / "mb_01_api"
    if _MB01_DIR.is_dir() and str(_MB01_DIR) not in sys.path:
        sys.path.append(str(_MB01_DIR))
    try:
        from app.core.config import Settings, get_settings
    except ImportError:
        from mb_01_api.app.core.config import Settings, get_settings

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


def _ensure_mb01_path() -> None:
    mb01_dir = Path(__file__).resolve().parents[3] / "mb_01_api"
    if mb01_dir.is_dir() and str(mb01_dir) not in sys.path:
        sys.path.append(str(mb01_dir))


@asynccontextmanager
async def _open_registry(provided: IngestionRegistry | None):
    if provided is not None:
        yield provided, provided.session
        return

    _ensure_mb01_path()
    engine = None
    try:
        from sqlalchemy import text
        from sqlalchemy.exc import InterfaceError, OperationalError
        try:
            from app.db.session import create_engine_and_sessionmaker
        except ImportError:
            from mb_01_api.app.db.session import create_engine_and_sessionmaker
    except ImportError:
        log.warning("Chưa cài sqlalchemy/asyncmy hoặc thiếu db.session, chạy không có MySQL registry")
        yield IngestionRegistry(session=None), None
        return

    try:
        engine, session_factory = create_engine_and_sessionmaker()
        async with session_factory() as session:
            try:
                await session.execute(text("SELECT 1"))
            except (OSError, OperationalError, InterfaceError) as exc:
                log.warning("Không kết nối được MySQL registry (%s), fallback sang session=None", exc)
                yield IngestionRegistry(session=None), None
                return
            yield IngestionRegistry(session=session), session
    finally:
        if engine is not None:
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
    for record in raw_records:
        try:
            cleaned = clean_record(record)
            if not cleaned:
                errors += 1
                continue
            source_id = str(cleaned[id_field])
            if not cleaned.get("enabled", True):
                active.pop(source_id, None)
                continue
            chunks = chunker(cleaned)
            if not chunks:
                log.warning("Tài liệu %s (%s) không tạo được chunk nào, bỏ qua", source_id, content_type)
                errors += 1
                continue
            if source_id in active:
                log.warning("Trùng source_id '%s' (%s), giữ bản ghi sau", source_id, content_type)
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


async def _run_verify(indexer: Indexer, registry: IngestionRegistry, settings: Settings) -> dict[str, Any]:
    active_alias = await indexer.get_alias_target()
    collection = active_alias or f"{settings.qdrant_collection}_v1"
    try:
        count = await indexer.count_points(collection)
        meta = await indexer.get_meta(collection)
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
    indexer = indexer or Indexer(settings=settings)
    owns_product_loader = product_loader is None

    if record_run is None:
        should_record_run = os.environ.get("INGESTION_MANAGED_RUN", "").lower() not in {"1", "true", "yes"}
    else:
        should_record_run = record_run

    async with _open_registry(registry) as (reg, session):
        if mode == "verify":
            try:
                return await _run_verify(indexer, reg, settings)
            finally:
                if owns_indexer and hasattr(indexer.client, "close"):
                    await indexer.client.close()

        run_id = await reg.start_run(mode) if should_record_run else None
        stats = {"added": 0, "updated": 0, "deleted": 0, "skipped": 0}
        product_loader = product_loader or ProductLoader()

        try:
            # 1. Load raw records
            log.info("Bắt đầu nạp dữ liệu (mode=%s)...", mode)
            faq_raw = (faq_loader or FAQLoader()).load()
            policy_raw = (policy_loader or PolicyLoader()).load()
            document_raw = (document_loader or DocumentLoader()).load()
            product_raw = await product_loader.load_all()
            product_error = getattr(product_loader, "last_error", None)

            if product_error is not None and mode == "full" and not isinstance(product_error, NotImplementedError):
                raise RuntimeError(f"Không thể nạp sản phẩm khi chạy full reindex: {product_error}")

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
            include_products = product_error is None
            if include_products:
                product_docs, product_errors = _prepare_records(
                    product_raw, content_type=ContentType.PRODUCT, id_field="product_id", chunker=chunk_product
                )
            else:
                product_docs, product_errors = {}, 0
                if not isinstance(product_error, NotImplementedError):
                    log.error(
                        "Bỏ qua đồng bộ PRODUCT ở chế độ incremental do lỗi nguồn sản phẩm: %s",
                        product_error,
                    )

            # 3. Xác định collection đích theo mode
            if mode == "full":
                kb_version = await indexer.next_version()
                target_collection = await indexer.ensure_collection(kb_version)
                collection_is_new = True
            else:
                active_col = await indexer.get_alias_target()
                if active_col and await indexer.client.collection_exists(active_col):
                    target_collection = active_col
                    kb_version = indexer.extract_version(target_collection) or "v1"
                    collection_is_new = False
                else:
                    kb_version = await indexer.next_version()
                    target_collection = await indexer.ensure_collection(kb_version)
                    collection_is_new = True

            # 4. Lập kế hoạch đồng bộ từ Registry (ADD / UPDATE / DELETE / SKIP)
            sources: list[tuple[str, dict[str, _PreparedDoc]]] = [
                (ContentType.FAQ.value, faq_docs),
                (ContentType.POLICY.value, policy_docs),
                (ContentType.DOCUMENT.value, document_docs),
            ]
            if include_products:
                sources.append((ContentType.PRODUCT.value, product_docs))

            docs_to_save: list[_PreparedDoc] = []
            chunks_to_upsert: list[ChunkPayload] = []
            delete_before_upsert: list[tuple[str, str]] = []
            docs_to_delete: list[tuple[str, str]] = []

            for content_type, doc_map in sources:
                plan = await reg.plan(content_type, {sid: d.doc_hash for sid, d in doc_map.items()})
                stats["added"] += len(plan["add"])
                stats["updated"] += len(plan["update"])
                stats["deleted"] += len(plan["delete"])
                stats["skipped"] += len(plan["skip"])

                for sid in plan["delete"]:
                    docs_to_delete.append((content_type, sid))

                if mode == "full":
                    selected_ids = plan["add"] + plan["update"] + plan["skip"]
                else:
                    selected_ids = plan["add"] + plan["update"] + (plan["skip"] if collection_is_new else [])
                    if not collection_is_new:
                        delete_before_upsert.extend((content_type, sid) for sid in plan["update"])

                for sid in selected_ids:
                    doc = doc_map[sid]
                    docs_to_save.append(doc)
                    chunks_to_upsert.extend(doc.chunks)

            log.info(
                "Kế hoạch ingestion (mode=%s, collection=%s): add=%d, update=%d, delete=%d, skip=%d, chunks=%d",
                mode, target_collection, stats["added"], stats["updated"],
                stats["deleted"], stats["skipped"], len(chunks_to_upsert),
            )

            # 5. Cập nhật Qdrant
            upserted_count = 0
            if chunks_to_upsert:
                upserted_count = await indexer.upsert(
                    target_collection,
                    chunks_to_upsert,
                    kb_version=kb_version,
                    delete_before_upsert=delete_before_upsert,
                )
            elif collection_is_new:
                await indexer.upsert_meta(target_collection, kb_version)
                upserted_count = 1

            if mode == "full":
                actual_count = await indexer.count_points(target_collection)
                if actual_count < len(chunks_to_upsert):
                    raise RuntimeError(
                        f"Collection '{target_collection}' thiếu điểm sau upsert ({actual_count} < {len(chunks_to_upsert)})"
                    )
                await indexer.switch_alias(settings.qdrant_collection, target_collection)
            else:
                if not collection_is_new:
                    for content_type, sid in docs_to_delete:
                        await indexer.delete_document(target_collection, content_type, sid)
                else:
                    await indexer.switch_alias(settings.qdrant_collection, target_collection)

            # 6. Cập nhật Registry trong MySQL sau khi Qdrant đã thành công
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
            await reg.commit()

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
                "skipped_invalid_records": faq_errors + policy_errors + document_errors + product_errors,
                "total_chunks_indexed": len(chunks_to_upsert),
                "total_points_upserted": upserted_count,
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
