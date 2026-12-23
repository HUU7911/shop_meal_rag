"""Tiện ích bảo mật còn lại của service Python.

Service này KHÔNG xác thực/phân quyền người dùng bằng JWT: việc đó do Spring `chat-server` (hoặc
Gateway) đảm nhiệm.
Python chỉ bảo vệ endpoint nội bộ bằng `X-Internal-Key` và tính rate limit theo IP.
"""

import hmac

from fastapi import Request

from mb_01_api.app.core.config import get_settings


def is_valid_internal_key(provided: str | None) -> bool:
    """So khớp X-Internal-Key theo thời gian không đổi (chống timing attack)."""
    configured = get_settings().internal_api_key.get_secret_value()
    if not configured or not provided:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), configured.encode("utf-8"))


def client_ip(request: Request) -> str:
    """IP client. X-Forwarded-For chỉ được tin khi TRUST_FORWARDED_FOR=true (chatbot không public ra
    ngoài Gateway) - nếu không, client có thể giả header để né rate limit."""
    if get_settings().trust_forwarded_for:
        forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        if forwarded:
            return forwarded[:64]
    return request.client.host if request.client else "unknown"
