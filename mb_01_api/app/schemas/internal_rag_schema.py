"""Hợp đồng nội bộ Spring (chat-service) -> FastAPI (RAG). Đây là hợp đồng nội bộ duy nhất giữa
hai dịch vụ (ghi chú trong file này).

Spring lo xác thực người dùng, lưu conversation/message và cắt lịch sử; FastAPI chỉ nhận
{câu hỏi, lịch sử, thông tin user} và trả {câu trả lời, intent, nguồn, trace}.
"""

from typing import Literal

from pydantic import Field, field_validator

from mb_01_api.app.schemas.chat_schema import ChatMetadata, Intent, SourceItem
from mb_01_api.app.schemas.common_schema import CamelModel

MAX_HISTORY_TURNS = 40
MAX_TURN_CHARS = 8000


class InternalUser(CamelModel):
    """Người hỏi, do Spring đã xác thực. `id` rỗng/null = khách."""

    id: str | None = Field(default=None, max_length=64)
    roles: list[str] = Field(default_factory=list, max_length=20)
    # JWT của người dùng, chỉ chuyển tiếp cho Order Service khi tra đơn hàng.
    token: str | None = Field(default=None, max_length=8192, repr=False)

    @field_validator("id", mode="before")
    @classmethod
    def _blank_id_is_guest(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("roles")
    @classmethod
    def _normalize_roles(cls, v: list[str]) -> list[str]:
        # Spring Security thường prefix ROLE_ -> chuẩn hóa về USER, ADMIN...
        return [r.strip().upper().removeprefix("ROLE_") for r in v if r and r.strip()]

    @property
    def is_guest(self) -> bool:
        return self.id is None


class InternalHistoryTurn(CamelModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=MAX_TURN_CHARS)


class InternalRagRequest(CamelModel):
    question: str = Field(min_length=1, max_length=4000)
    history: list[InternalHistoryTurn] = Field(default_factory=list, max_length=MAX_HISTORY_TURNS)
    user: InternalUser = Field(default_factory=InternalUser)

    @field_validator("question")
    @classmethod
    def _question_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question không được để trống")
        return v


class InternalRagResponse(CamelModel):
    answer: str
    intent: Intent
    sources: list[SourceItem] = Field(default_factory=list)
    metadata: ChatMetadata = Field(default_factory=ChatMetadata)
    # Dict thuần JSON (retrieved/dropped/latency...), Spring lưu cùng message để truy ngược khi
    # có feedback.
    trace: dict = Field(default_factory=dict)
