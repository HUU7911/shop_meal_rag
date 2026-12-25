"""Dựng RAGEngine từ Settings. Gọi một lần trong lifespan (main.py) khi RAG_ENABLED=true.

Nạp model là việc nặng (có thể tải vài GB lần đầu) -> chạy trong thread, không chặn event loop.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

from qdrant_client import AsyncQdrantClient

from mb_01_api.app.core.errors import ConfigurationError
from mb_02_embedding.app.embedding.embedding_service import EmbeddingService
from mb_02_embedding.app.rag.context_builder import ContextBuilder
from mb_02_embedding.app.rag.guardrails import Guardrails
from mb_02_embedding.app.rag.intent_router import IntentRouter
from mb_02_embedding.app.rag.llm_service import LLMService
from mb_02_embedding.app.rag.prompt_builder import PromptBuilder
from mb_02_embedding.app.rag.query_processor import QueryProcessor
from mb_02_embedding.app.rag.rag_engine import DefaultRAGEngine
from mb_02_embedding.app.rag.reranker import Reranker
from mb_02_embedding.app.rag.retriever import Retriever

log = logging.getLogger("app.rag.factory")


async def build_retrieval_stack(settings):
    """(client, embedder, retriever, reranker) – dùng chung cho engine và script eval/seed."""
    api_key = settings.qdrant_api_key.get_secret_value() or None
    client = AsyncQdrantClient(url=settings.qdrant_url, api_key=api_key)
    embedder = await asyncio.to_thread(
        EmbeddingService,
        settings.embedding_model,
        settings.embedding_dim,
        settings.embedding_device,
        lexical=getattr(settings, "hybrid_enabled", False),
    )
    reranker = await asyncio.to_thread(
        Reranker,
        settings.rerank_model,
        enabled=settings.rerank_enabled,
        device=getattr(settings, "rerank_device", "") or settings.embedding_device,
        max_length=getattr(settings, "rerank_max_length", 512),
    )
    retriever = Retriever(
        client,
        embedder,
        collection=settings.qdrant_collection,
        hybrid_enabled=settings.hybrid_enabled,
        top_k=settings.retrieval_top_k,
    )
    return client, embedder, retriever, reranker


async def build_rag_engine(
    settings, product_client, order_client
) -> tuple[DefaultRAGEngine, Callable[[], Awaitable[None]]]:
    use_llm = settings.llm_enabled
    if use_llm and not settings.llm_model:
        raise ConfigurationError("LLM_ENABLED=true nhưng LLM_MODEL chưa cấu hình")
    if not use_llm and not (settings.rerank_enabled or not settings.hybrid_enabled):
        raise ConfigurationError(
            "Chế độ không LLM cần điểm lọc đáng tin: hãy bật RERANK_ENABLED=true (khuyến nghị) "
            "hoặc đặt HYBRID_ENABLED=false"
        )
    client, embedder, retriever, reranker = await build_retrieval_stack(settings)
    await retriever.verify()  # lệch dim/model -> dừng khởi động với lỗi rõ ràng
    llm = LLMService(settings) if use_llm else None
    engine = DefaultRAGEngine(
        settings=settings,
        retriever=retriever,
        reranker=reranker,
        query_processor=QueryProcessor(llm),
        router=await asyncio.to_thread(IntentRouter, enabled=settings.intent_ml_enabled),
        guardrails=Guardrails(
            max_length=settings.message_max_length, support_contact=settings.support_contact
        ),
        context_builder=ContextBuilder(),
        prompt_builder=PromptBuilder() if use_llm else None,
        llm=llm,
        product_client=product_client,
        order_client=order_client,
    )

    async def close() -> None:
        if llm is not None:
            await llm.aclose()
        await client.close()

    log.info(
        "RAGEngine sẵn sàng (chế độ=%s, embedding=%s, rerank=%s, hybrid=%s)",
        "LLM" if use_llm else "KHÔNG LLM (trích xuất + mẫu câu)",
        embedder.model_name,
        settings.rerank_enabled,
        settings.hybrid_enabled and embedder.supports_sparse,
    )
    return engine, close
