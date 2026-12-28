"""Hỏi chung về đồ ngọt/tráng miệng: liệt kê thẳng từ thực đơn, không để LLM đoán."""

import re

from mb_02_embedding.app.rag.query_processor import extract_filters
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.tools.nutrition_search import AVAILABLE, _knowledge
from mb_02_embedding.app.rag.utils import strip_accents

_SWEET = re.compile(r"\b(?:do ngot|mon ngot|trang mieng)\b")
# "kiêng đồ ngọt", "không ăn đồ ngọt" không phải là xin gợi ý đồ ngọt.
_AVOID = re.compile(
    r"\b(?:khong (?:an|thich|muon|dung)|kieng|tranh|han che|bo) (?:\w+ )?"
    r"(?:do ngot|mon ngot|trang mieng)\b"
)


def wants_dessert(question: str) -> bool:
    q = " ".join(strip_accents(question).split())
    return bool(_SWEET.search(q)) and not _AVOID.search(q)


def wants_drinks(question: str) -> bool:
    q = " ".join(strip_accents(question).split())
    drinks = r"(?:do uong|thuc uong|nuoc uong)"
    avoid = rf"\b(?:khong (?:uong|muon|can|dung|lay)|tranh|bo) (?:\w+ )?{drinks}\b"
    return bool(re.search(rf"\b{drinks}\b", q)) and not re.search(avoid, q)


async def dessert_answer(client, question: str) -> str:
    filters = extract_filters(question)
    high, low = filters.get("max_price"), filters.get("min_price", 0)
    found: dict[str, list] = {}
    async for item in client.iter_all():  # giá và tình trạng lấy trực tiếp
        info = _knowledge().get(item.product_id)
        if info is None or info["danh_muc"] != "Tráng miệng":
            continue
        if item.status.strip().upper() not in AVAILABLE or item.price < low:
            continue
        if high is None or item.price <= high:
            found.setdefault(info["mon_goc"], []).append(item)
    if not found:
        return "Hiện mình chưa thấy món tráng miệng còn hàng phù hợp. Bạn thử đổi mức giá nhé."
    # Mỗi món một dòng, lấy phiên bản rẻ nhất.
    items = sorted((min(v, key=lambda i: i.price) for v in found.values()), key=lambda i: i.price)
    lines = ["Shop có các món ngọt sau (đều còn hàng):", ""]
    lines += [f"{n}. **{i.name}** — {format_price(i.price)}" for n, i in enumerate(items, 1)]
    return "\n".join([*lines, "", "Giá món chưa bao gồm phí giao hàng."])
