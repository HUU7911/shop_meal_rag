"""Gợi ý món theo nhu cầu dinh dưỡng / ăn chay. Số dinh dưỡng chỉ là ước tính.

Dị ứng KHÔNG xử lý ở đây: allergy_answer trong rag_engine vẫn chạy trước.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from mb_02_embedding.app.rag.query_processor import extract_filters
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.utils import strip_accents

DATA = Path(__file__).resolve().parents[4] / "data/products/product_knowledge_clean.json"
AVAILABLE = {"AVAILABLE", "IN_STOCK", "ACTIVE"}

# (mẫu câu không dấu, trường dinh dưỡng, hướng: -1 càng cao càng tốt, nhãn, đơn vị)
NEEDS = [
    (r"(nhieu|giau|tang) (dam|protein)", "protein_g", -1, "đạm", "g"),
    (r"it (beo|dau mo|chat beo)", "fat_g", 1, "béo", "g"),
    (r"(it|han che|giam) (muoi|natri)|an nhat", "sodium_mg", 1, "natri", "mg"),
    (r"it (calo|nang luong)|giam can", "calories_kcal", 1, "năng lượng", " kcal"),
]


@lru_cache(maxsize=1)
def _knowledge() -> dict:
    return {r["product_id"]: r for r in json.loads(DATA.read_text(encoding="utf-8"))}


def parse_need(question: str):
    q = strip_accents(question).lower()
    needs = [n for n in NEEDS if re.search(rf"\b(?:{n[0]})\b", q)]
    vegetarian = bool(re.search(r"(?<!khong )\b(an chay|mon chay|do chay)\b", q))
    return (needs, vegetarian) if needs or vegetarian else None


async def nutrition_answer(client, question: str, size: int = 4) -> str | None:
    parsed = parse_need(question)
    if parsed is None:
        return None
    needs, vegetarian = parsed
    q = strip_accents(question).lower()
    drinks = bool(re.search(r"\b(do uong|thuc uong)\b", q))
    dessert = "trang mieng" in q
    filters = extract_filters(question)
    low, high = filters.get("min_price"), filters.get("max_price")

    rows = []
    async for item in client.iter_all():  # giá và tình trạng lấy trực tiếp
        info = _knowledge().get(item.product_id)
        if info is None or item.status.strip().upper() not in AVAILABLE:
            continue
        if (high is not None and item.price > high) or (low is not None and item.price < low):
            continue
        category = info["danh_muc"]
        if drinks or dessert:
            if category != ("Đồ uống" if drinks else "Tráng miệng"):
                continue
        elif category in ("Đồ uống", "Tráng miệng"):
            continue
        if vegetarian and category != "Món chay":
            continue
        rows.append((item, info))

    if not rows:
        return "Mình chưa tìm thấy món còn hàng khớp yêu cầu. Bạn muốn đổi mức giá hoặc tiêu chí không?"

    top = {key: max(i["dinh_duong_uoc_tinh"][key] for _, i in rows) or 1 for _, key, *_ in needs}

    def rank(row):
        nutrition = row[1]["dinh_duong_uoc_tinh"]
        return sum(s * nutrition[k] / top[k] for _, k, s, *_ in needs), row[0].price

    lines, seen = ["Bạn có thể tham khảo (đều còn hàng):", ""], set()
    for item, info in sorted(rows, key=rank):
        if info["mon_goc"] in seen:
            continue
        seen.add(info["mon_goc"])
        values = ", ".join(
            f"{label} khoảng {info['dinh_duong_uoc_tinh'][key]}{unit}"
            for _, key, _, label, unit in needs
        )
        lines.append(f"- **{item.name}** — {format_price(item.price)}" + (f" ({values})" if values else ""))
        if len(seen) == size:
            break
    if needs:
        lines += ["", "Số dinh dưỡng là ước tính theo khẩu phần giả định, không thay cho tư vấn y tế."]
    if vegetarian:
        lines += ["", "Bạn nên hỏi quán về nước dùng, sốt và gia vị để chắc chắn món hoàn toàn chay."]
    return "\n".join(lines)