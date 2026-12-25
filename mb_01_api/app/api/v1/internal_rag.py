"""Endpoint NỘI BỘ cho Spring chat-service. Không dành cho frontend, không dùng JWT người dùng.

Bảo vệ bằng X-Internal-Key (so khớp hằng thời gian). Chưa cấu hình INTERNAL_API_KEY thì từ chối
tất cả.
Triển khai: chỉ bind localhost / mạng nội bộ, không public ra ngoài (xem docs/SECURITY.md).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse

from mb_01_api.app.api.sse import SSE_HEADERS, encode_sse
from mb_01_api.app.core.config import get_settings
from mb_01_api.app.core.dependencies import get_rag_engine
from mb_01_api.app.core.errors import AuthenticationError, ValidationFailed
from mb_01_api.app.core.security import is_valid_internal_key
from mb_01_api.app.schemas.internal_rag_schema import InternalRagRequest, InternalRagResponse
from mb_01_api.app.services.internal_rag_service import InternalRagService


async def require_internal_key(
    x_internal_key: Annotated[str | None, Header(alias="X-Internal-Key")] = None,
) -> None:
    if not is_valid_internal_key(x_internal_key):
        raise AuthenticationError("Thiếu hoặc sai X-Internal-Key.")


router = APIRouter(dependencies=[Depends(require_internal_key)])


def _service(request: Request) -> InternalRagService:
    return InternalRagService(get_rag_engine(request))


def _validate_length(body: InternalRagRequest) -> None:
    limit = get_settings().message_max_length
    if len(body.question) > limit:
        raise ValidationFailed(f"Câu hỏi quá dài (tối đa {limit} ký tự).")


@router.post("/answer", response_model=InternalRagResponse, response_model_by_alias=True)
async def answer(body: InternalRagRequest, request: Request) -> InternalRagResponse:
    """Trả lời đầy đủ một câu hỏi."""
    _validate_length(body)
    return await _service(request).answer(body)


@router.post("/stream")
async def stream(body: InternalRagRequest, request: Request):
    """SSE: token, sources, done, error (cùng định dạng /chat/stream, nhưng `done` là
    InternalRagResponse)."""
    _validate_length(body)
    events = _service(request).stream(body)
    return StreamingResponse(
        encode_sse(events), media_type="text/event-stream", headers=SSE_HEADERS
    )
