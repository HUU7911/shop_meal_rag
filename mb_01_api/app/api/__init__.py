from fastapi import APIRouter

from mb_01_api.app.api.v1 import (
    admin,
    admin_faq,
    chat,
    conversations,
    feedback,
    health,
    history,
    internal_rag,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(chat.router, tags=["chat"])
api_router.include_router(conversations.router, tags=["conversations"])
api_router.include_router(history.router, tags=["history"])
api_router.include_router(feedback.router, tags=["feedback"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(internal_rag.router, prefix="/internal/rag", tags=["internal"])
api_router.include_router(admin_faq.router, prefix="/admin/faq", tags=["admin"])
