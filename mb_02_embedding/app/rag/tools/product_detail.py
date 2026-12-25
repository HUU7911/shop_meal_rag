"""Tool chi tiết 1 sản phẩm (giá, còn hàng) qua ProductClient.get – luôn LIVE."""

import logging
import re

from mb_01_api.app.core.errors import UpstreamUnavailableError
from mb_01_api.app.integrations.product_client import ProductInfo
from mb_01_api.app.schemas.chat_schema import SourceType
from mb_02_embedding.app.rag.query_processor import (
    ProcessedQuery,
    _resolve_selection,
    semantic_query,
    to_vnd,
)
from mb_02_embedding.app.rag.tools.common import (
    UNAVAILABLE_NOTE,
    format_price,
    product_data,
    render_product,
)
from mb_02_embedding.app.rag.types import HistoryTurn, Hit, ToolResult
from mb_02_embedding.app.rag.utils import has_phrase, strip_accents

log = logging.getLogger("app.rag.tools")


def _mentioned(items: list[ProductInfo], text: str) -> list[ProductInfo]:
    plain = strip_accents(text)
    return [
        item
        for item in items
        if has_phrase(
            plain, [re.escape(strip_accents(item.name)), re.escape(item.product_id.lower())]
        )
    ]


def _clarify(items: list[ProductInfo]) -> str:
    options = [
        f"{n}. {item.name} — {format_price(item.price)}" for n, item in enumerate(items[:5], 1)
    ]
    return (
        "Bạn muốn hỏi phiên bản nào?\n\n" + "\n".join(options) + "\n\nBạn chọn số hoặc tên món nhé."
    )


async def resolve_detail(
    client, pq: ProcessedQuery, history: list[HistoryTurn]
) -> tuple[str | None, str | None]:
    """Trả mã món đã xác định hoặc câu hỏi làm rõ. Không dùng thứ hạng để đoán phiên bản."""
    keyword = pq.selected_name or semantic_query(pq.product_reference or pq.original)
    phrase = re.sub(r"^(?:mon|san pham) ", "", strip_accents(keyword))
    previous = ""
    if pq.product_reference:
        previous = next((t.content for t in reversed(history) if t.role == "assistant"), "")
        if len(history) >= 3:
            prior_choice = _resolve_selection(pq.product_reference, history[:-2])
            if prior_choice:
                phrase = strip_accents(prior_choice)

    # Một phiên bản có thể đã bị loại khỏi top K. Tìm lại theo tên trong danh mục thật.
    try:
        rows, _ = await client.search(keyword=phrase, size=20)
    except Exception as exc:
        log.warning("Không tra được phiên bản món", exc_info=True)
        raise UpstreamUnavailableError("Không tra được phiên bản món") from exc
    candidates = [
        item
        for item in rows
        if item.status.strip().upper() != "HIDDEN"
        and has_phrase(strip_accents(item.name), [re.escape(phrase)])
    ]
    if not candidates:
        if previous and len(rows) == 1 and _mentioned(rows, previous):
            return rows[0].product_id, None
        return None, None

    exact = [item for item in candidates if strip_accents(item.name) == phrase]
    if exact:
        candidates = exact
    if previous:
        named = _mentioned(candidates, previous)
        if named:
            candidates = named
        else:
            prices = {
                to_vnd(n, unit)
                for n, unit in re.findall(
                    r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d{1,9})\s*(k|nghin|ngan|d|vnd|dong)\b",
                    strip_accents(previous),
                )
            }
            if len(prices) == 1:
                matching = [item for item in candidates if item.price in prices]
                if not matching:
                    return None, _clarify(candidates)
                candidates = matching
    if len(candidates) != 1:
        return None, _clarify(candidates)
    return candidates[0].product_id, None


def resolve_retrieved_detail(
    pq: ProcessedQuery, history: list[HistoryTurn], hits: list[Hit]
) -> tuple[str | None, str | None]:
    """Dùng truy xuất ngữ nghĩa khi danh mục không khớp trực tiếp."""
    previous = next((t.content for t in reversed(history) if t.role == "assistant"), "")
    text = strip_accents(previous if pq.product_reference else pq.original)
    matched = {
        hit.product_id for hit in hits
        if hit.title and has_phrase(text, [re.escape(strip_accents(hit.title))])
    }
    if len(matched) == 1:
        return matched.pop(), None
    if len(hits) == 1 and not pq.selected_name and (
        not pq.product_reference or strip_accents(pq.product_reference).startswith("mon nay ")
    ):
        return hits[0].product_id, None
    if hits:
        return None, "Bạn cho mình biết tên đầy đủ và phiên bản món cần tra nhé."
    return None, None


async def product_detail(client, product_id: str) -> ToolResult:
    try:
        info = await client.get(product_id)
    except Exception:  # noqa: BLE001 - lỗi tool không được làm hỏng cả lượt chat
        log.warning("product_detail(%s) lỗi", product_id, exc_info=True)
        return ToolResult(
            "product_detail",
            SourceType.PRODUCT,
            product_id,
            product_id,
            UNAVAILABLE_NOTE,
            ok=False,
            found=False,
        )
    if info is None:
        return ToolResult(
            "product_detail",
            SourceType.PRODUCT,
            product_id,
            product_id,
            f"Không tìm thấy sản phẩm {product_id}.",
            found=False,
        )
    return ToolResult(
        "product_detail",
        SourceType.PRODUCT,
        info.product_id,
        info.name,
        render_product(info),
        url=info.url,
        data=product_data(info),
    )
