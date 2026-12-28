"""Ưu tiên cụm từ khớp tên món, sau đó dùng kết quả ngữ nghĩa và tìm theo bộ lọc.

Giá và trạng thái lấy từ nguồn sản phẩm. Món tạm ẩn chỉ được tra cứu qua product_detail.
"""

import asyncio
import logging
import math
import re

from mb_01_api.app.core.errors import UpstreamUnavailableError
from mb_01_api.app.schemas.chat_schema import SourceType
from mb_02_embedding.app.rag.tools.common import UNAVAILABLE_NOTE, product_data, render_product
from mb_02_embedding.app.rag.types import ToolResult
from mb_02_embedding.app.rag.utils import strip_accents

log = logging.getLogger("app.rag.tools")


def _matches_filters(info, filters: dict) -> bool:
    # Kết quả ngữ nghĩa dùng get() nên vẫn có thể chứa món đã bị ẩn.
    if info.status.strip().upper() == "HIDDEN":
        return False
    if (hi := filters.get("max_price")) is not None and info.price > hi:
        return False
    if (lo := filters.get("min_price")) is not None and info.price < lo:
        return False
    return True


def _to_result(info) -> ToolResult:
    return ToolResult(
        "product_search",
        SourceType.PRODUCT,
        info.product_id,
        info.name,
        render_product(info),
        url=info.url,
        data=product_data(info),
    )


def _dish_keyword(keyword: str) -> str:
    words = keyword.split()
    plain = [strip_accents(w) for w in words]
    if plain == ["an"]:  # "ăn gì" còn lại "ăn": hỏi chung, không phải tên món
        return "đồ ăn"
    if len(words) < 2 or plain[0] != "mon":
        return keyword
    if plain[1] != "an":
        return " ".join(words[1:])
    if len(words) > 2 and plain[2] != "vat":
        # Giữ "ăn tối": nếu chỉ còn "tối", bỏ dấu sẽ khớp nhầm với "tỏi".
        meal = plain[2] in {"sang", "trua", "chieu", "toi"}
        return " ".join(words[1:] if meal else words[2:])
    return keyword


async def available_menu_search(
    client, *, dish: str = "", maximum: int | None = None, size: int = 5
) -> list[ToolResult]:
    """Lọc trước khi lấy top món, kể cả khi trang đầu chỉ có đồ uống hoặc món hết."""
    found = {}
    seen = set()
    for page in range(1, 101):
        rows, total = await client.search(max_price=maximum, page=page, size=50)
        before = len(seen)
        for item in rows:
            seen.add(item.product_id)
            if item.status.strip().upper() not in {"AVAILABLE", "IN_STOCK", "ACTIVE"}:
                continue
            if not math.isfinite(item.price) or item.price <= 0:
                continue
            if maximum is not None and item.price > maximum:
                continue
            category = strip_accents(item.category or "")
            if dish == "mi" and not re.match(r"^mi(?:\s|$)", strip_accents(item.name)):
                continue
            if (
                    dish
                    and dish != category
                    and not re.search(rf"(?<!\w){re.escape(dish)}(?!\w)", strip_accents(item.name))
            ):
                continue
            found[item.product_id] = item
        if len(seen) >= total:
            break
        if len(seen) == before:
            raise UpstreamUnavailableError("Trang thực đơn không đầy đủ")
    else:
        raise UpstreamUnavailableError("Quá nhiều trang thực đơn")

    def priority(item):
        main = (
                strip_accents(item.category or "")
                in {"com", "mon chinh", "mon nuoc", "mon chay", "an sang", "rice", "main"}
                or strip_accents(item.product_type or "") == "main"
        )
        return not main, item.price, item.name

    return [_to_result(item) for item in sorted(found.values(), key=priority)[:size]]


async def product_search(
        client,
        *,
        product_ids: list[str],
        filters: dict,
        keyword: str | None = None,
        size: int = 5,
) -> list[ToolResult]:
    results: list[ToolResult] = []
    failed = False
    # Prefer a complete dish name over approximate semantic matches.
    if keyword:
        keyword = _dish_keyword(keyword)
        phrase = strip_accents(keyword)
        try:
            matches, _ = await client.search(
                keyword=keyword,
                category=filters.get("category"),
                min_price=filters.get("min_price"),
                max_price=filters.get("max_price"),
                page=1,
                size=size,
            )
            matches = [item for item in matches if _matches_filters(item, filters)]
            exact = [
                _to_result(item)
                for item in matches
                if re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", strip_accents(item.name))
            ]
            if exact:
                return exact
            results = [_to_result(item) for item in matches]
        except Exception:
            log.warning("Không tra được tên món", exc_info=True)
            failed = True
    if product_ids:
        infos = await asyncio.gather(
            *(client.get(pid) for pid in product_ids[:size]), return_exceptions=True
        )
        semantic = []
        for pid, info in zip(product_ids[:size], infos, strict=True):
            if isinstance(info, Exception):
                log.warning("product_search: get(%s) lỗi: %s", pid, info)
                failed = True
            elif info is not None and _matches_filters(info, filters):
                semantic.append(_to_result(info))
        results = semantic or results
    wants_food = bool(
        re.fullmatch(r"do an|mon an|an (sang|trua|chieu|toi)", strip_accents(keyword or "").strip())
    )
    # Chỉ bỏ từ khóa khi khách hỏi chung về thực đơn hoặc một bữa ăn.
    if not results and (not keyword or wants_food):
        try:
            items, _total = await client.search(
                category=filters.get("category"),
                min_price=filters.get("min_price"),
                max_price=filters.get("max_price"),
                page=1,
                size=50 if wants_food else size,
            )
            if wants_food:
                items = [i for i in items if strip_accents(i.category or "") != "do uong"]
                items.sort(key=lambda i: i.status.strip().upper() == "OUT_OF_STOCK")
            results = [_to_result(i) for i in items[:size] if _matches_filters(i, filters)]
        except Exception:  # noqa: BLE001
            log.warning("product_search: search lỗi", exc_info=True)
            failed = True
    if not results and failed:
        return [
            ToolResult(
                "product_search",
                SourceType.PRODUCT,
                "-",
                "-",
                UNAVAILABLE_NOTE,
                ok=False,
                found=False,
            )
        ]
    return results
