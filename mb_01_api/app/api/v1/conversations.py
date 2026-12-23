from fastapi import APIRouter, status

from mb_01_api.app.core.dependencies import ConversationServiceDep
from mb_01_api.app.schemas.history_schema import ConversationItem

router = APIRouter()


@router.post(
    "/conversations",
    response_model=ConversationItem,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(service: ConversationServiceDep) -> ConversationItem:
    """Tạo conversation mới (không gắn với người dùng; `conversation_id` ngẫu nhiên đóng vai trò
    bí mật)."""
    return await service.create(None)
