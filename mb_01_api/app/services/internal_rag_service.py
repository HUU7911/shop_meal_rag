"""Gọi RAGEngine cho Spring. KHÔNG đọc/ghi MySQL, không giữ trạng thái hội thoại.

Chính sách khách (guest) áp dụng ở đây lần nữa dù Spring cũng kiểm: khách không bao giờ nhận
dữ liệu đơn hàng, kể cả khi RAG lỗi (phòng thủ nhiều lớp, giống ChatService).
"""

import logging
from collections.abc import AsyncIterator
from contextlib import aclosing

from mb_01_api.app.core.errors import AppError
from mb_01_api.app.core.logging import request_id_ctx
from mb_01_api.app.schemas.chat_schema import ChatMetadata
from mb_01_api.app.schemas.internal_rag_schema import InternalRagRequest, InternalRagResponse
from mb_01_api.app.services.chat_mapper import trace_to_dict
from mb_01_api.app.services.chat_service import ChatStreamEvent, enforce_guest_policy
from mb_02_embedding.app.rag.types import HistoryTurn, RAGRequest, RAGResult, RAGUser

log = logging.getLogger("app.services.internal_rag")


def _to_rag_request(body: InternalRagRequest, request_id: str) -> RAGRequest:
    return RAGRequest(
        question=body.question,
        history=[HistoryTurn(role=t.role, content=t.content) for t in body.history],
        user=RAGUser(user_id=body.user.id, roles=tuple(body.user.roles), token=body.user.token),
        request_id=request_id,
    )


def _to_response(result: RAGResult) -> InternalRagResponse:
    return InternalRagResponse(
        answer=result.answer,
        intent=result.intent,
        sources=[
            s.model_dump() for s in result.sources
        ],  # dict -> SourceItem: không phụ thuộc đường import của lớp
        metadata=ChatMetadata(
            model=result.trace.model,
            prompt_version=result.trace.prompt_version,
            retrieval_count=len(result.trace.retrieved),
            fallback=result.fallback_reason,
        ),
        trace=trace_to_dict(result.trace),
    )


class InternalRagService:
    def __init__(self, rag_engine):
        self.rag = rag_engine

    async def answer(self, body: InternalRagRequest) -> InternalRagResponse:
        rag_request = _to_rag_request(body, request_id_ctx.get())
        result = await self.rag.invoke(rag_request)
        return _to_response(enforce_guest_policy(body.user.is_guest, result))

    async def stream(self, body: InternalRagRequest) -> AsyncIterator[ChatStreamEvent]:
        """Phát các sự kiện token, sources, done hoặc error theo giao thức SSE."""
        request_id = request_id_ctx.get()
        rag_request = _to_rag_request(body, request_id)
        final: RAGResult | None = None
        try:
            async with aclosing(self.rag.stream(rag_request)) as events:
                async for event in events:
                    if event.type == "token":
                        yield ChatStreamEvent("token", {"text": event.data})
                    elif event.type == "sources":
                        if not (
                            body.user.is_guest and any(s.type.value == "ORDER" for s in event.data)
                        ):
                            yield ChatStreamEvent(
                                "sources",
                                {
                                    "sources": [
                                        s.model_dump(by_alias=True, mode="json") for s in event.data
                                    ]
                                },
                            )
                    elif event.type == "done":
                        final = event.data
                        break
                    elif event.type == "error":
                        yield _error("GENERATION_ERROR", str(event.data), request_id)
                        return
            if final is None:
                yield _error("GENERATION_ERROR", "Luồng trả lời kết thúc bất thường.", request_id)
                return
            response = _to_response(enforce_guest_policy(body.user.is_guest, final))
            yield ChatStreamEvent("done", response.model_dump(by_alias=True, mode="json"))
        except AppError as exc:
            log.warning("Stream RAG lỗi: %s", exc.code, exc_info=exc)
            yield _error(exc.code, exc.message, request_id)
        except Exception:  # noqa: BLE001 - không lộ chi tiết nội bộ; CancelledError không bị bắt
            log.exception("Stream RAG lỗi không mong đợi")
            yield _error("INTERNAL_ERROR", "Đã xảy ra lỗi hệ thống.", request_id)


def _error(code: str, message: str, request_id: str) -> ChatStreamEvent:
    return ChatStreamEvent("error", {"code": code, "message": message, "requestId": request_id})
