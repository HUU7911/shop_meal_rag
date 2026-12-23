from fastapi import APIRouter, Depends

from mb_01_api.app.core.dependencies import FeedbackServiceDep, enforce_rate_limit
from mb_01_api.app.schemas.feedback_schema import FeedbackRequest, FeedbackResponse

router = APIRouter()


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    response_model_by_alias=True,
    dependencies=[Depends(enforce_rate_limit)],
)
async def submit_feedback(body: FeedbackRequest, service: FeedbackServiceDep) -> FeedbackResponse:
    """Gửi feedback cho câu trả lời của chatbot (service xác minh message thuộc conversation
    không gắn user)."""
    feedback_id = await service.submit(None, body)
    return FeedbackResponse(feedback_id=feedback_id)
