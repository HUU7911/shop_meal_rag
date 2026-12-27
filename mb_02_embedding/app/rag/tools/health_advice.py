"""Chọn món theo tình trạng sức khỏe, dựa trên data/documents/health_rules/*.json.

Kết quả hoàn toàn tất định (không gọi LLM, không qua vector search): LLM không được
quyền quyết định món nào phù hợp với người bệnh. Bộ luật chưa được duyệt
(enabled_for_production=false) chỉ chạy khi bật HEALTH_RULES_ALLOW_DRAFT.
"""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from mb_02_embedding.app.rag.query_processor import extract_filters
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.tools.nutrition_search import AVAILABLE, _knowledge

RULES_DIR = Path(__file__).resolve().parents[4] / "data/documents/health_rules"
LEVELS = ["tranh", "han_che", "chua_du_du_lieu", "phu_hop"]  # chặt nhất đứng trước
SWEETS = ("Đồ uống", "Tráng miệng")
ED_MESSAGE = (
    "Mình chưa gợi ý món giảm cân lúc này. Bạn đang thấy trong người thế nào? "
    "Bạn nên trao đổi sớm với bác sĩ về chuyện ăn uống; nếu thấy choáng, ngất hoặc "
    "rất mệt, hãy đến cơ sở y tế ngay."
)
DEFAULT_DISCLAIMER = "Gợi ý tham khảo, không thay cho tư vấn của bác sĩ hoặc chuyên gia dinh dưỡng."

# Ngoài phạm vi: (bệnh áp dụng, mẫu). None = mọi bộ luật.
OUT_OF_SCOPE = [
    (None, r"mang thai|có thai|bà bầu|đang bầu|thai kỳ|cho con bú"),
    (None, r"trẻ em|em bé|bé nhà|con (?:tôi|mình|em)\b|\b(?:[1-9]|1[0-7]) tuổi"),
    ({"type2_diabetes"}, r"insulin|típ 1|tuýp 1|type 1|bệnh gan"),
    ({"hypertension"}, r"suy tim"),
    ({"gout"}, r"cơn gút|cơn gout|gút cấp|gout cấp"),
]
FOOD_TURN = r"\b(ăn|uống|món|gợi ý|thực đơn|được không|chọn gì|đồ uống|tráng miệng)\b"


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", str(text or "")).lower()


def plain(text: str) -> str:
    text = unicodedata.normalize("NFD", nfc(text).replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def has_word(text: str, word: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) is not None


def mentions(question: str, phrase: str) -> bool:
    """Khớp có dấu; cụm từ nhiều chữ khớp thêm dạng không dấu (khách gõ 'tieu duong')."""
    q, p = nfc(question), nfc(phrase)
    return has_word(q, p) or (" " in p and q == plain(q) and has_word(q, plain(p)))


@lru_cache(maxsize=1)
def load_rules() -> dict:
    rules = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(RULES_DIR.glob("*.json"))]
    return {r["health_condition"]: r for r in rules}


def detect(question: str) -> list[str]:
    return [
        name for name, rule in load_rules().items()
        if any(mentions(question, k) for k in rule["triggers"]["keywords"])
    ]


def conditions(turns: list[str]) -> list[str]:
    """Cộng dồn bệnh qua các lượt; 'tôi chỉ bị X' thì bỏ các bệnh đã nhắc trước đó."""
    active: list[str] = []
    for text in turns:
        found = detect(text)
        if found and re.search(r"\bchỉ (?:bị|có|hỏi)\b", nfc(text)):
            active = found
        else:
            active += [c for c in found if c not in active]
    return active


def _safety(question: str, active: list[str]) -> str | None:
    """Cấp cứu / hạ đường huyết / rối loạn ăn uống: luôn đứng trước mọi gợi ý món."""
    rules = load_rules()
    q = re.sub(r"nước (?:sốt|xốt)", "", nfc(question))
    urgent = None
    for name, rule in rules.items():
        safety = rule.get("safety", {})
        if any(mentions(q, k) for k in safety.get("hypoglycemia_keywords", [])):
            return safety["hypoglycemia_message"] + " Nếu lơ mơ hoặc ngất, gọi 115 ngay."
        if any(mentions(q, k) for k in safety.get("eating_disorder_keywords", [])):
            return ED_MESSAGE
        if name in active:
            if any(mentions(q, k) for k in safety.get("emergency_keywords", [])):
                return safety["emergency_message"]
            if any(mentions(q, k) for k in safety.get("urgent_keywords", [])):
                urgent = safety["urgent_message"]
    return urgent


def _hit(rule: dict, dish: dict) -> bool:
    if "categories" in rule and dish["danh_muc"] not in rule["categories"]:
        return False
    if "formula" in rule:
        n = dish["dinh_duong_uoc_tinh"]
        formula = rule["formula"]
        if formula in ("fat_ratio", "fat_g*9/calories_kcal"):
            value = n["fat_g"] * 9 / n["calories_kcal"] if n["calories_kcal"] else 0
        else:
            value = n[formula]  # tên lạ -> KeyError, không âm thầm bỏ luật
        if rule["operator"] != ">":
            raise ValueError(f"Toán tử chưa hỗ trợ: {rule['operator']}")
        return value > rule["value"]
    if "field" in rule:
        values = [nfc(v) for v in dish.get(rule["field"]) or []]
        if any(nfc(c) in values for c in rule["contains_any"]):
            return True
    words = rule.get("whole_words", [])
    return any(has_word(nfc(dish.get(f)), nfc(w)) for f in rule.get("fields", []) for w in words)


def evaluate(dish: dict, conditions: list[str]) -> tuple[str, list[str]]:
    """Mức chặt nhất qua mọi bệnh, kèm lý do."""
    levels, reasons = ["phu_hop"], []
    for name in conditions:
        spec = load_rules()[name]["dish_rules"]
        if dish["danh_muc"] in spec.get("skip_categories", []):
            levels.append("chua_du_du_lieu")
            continue
        required = spec.get("required_fields", [])
        if isinstance(required, dict):
            exempt = dish["danh_muc"] in required.get("except_categories", [])
            required = [] if exempt else required["fields"]
        if any(not dish.get(f) for f in required):
            levels.append(spec.get("on_missing", "chua_du_du_lieu"))
        for rule in spec["rules"]:
            if _hit(rule, dish):
                levels.append(rule["level"])
                reasons.append(rule["reason_vi"])
    return min(levels, key=LEVELS.index), list(dict.fromkeys(reasons))


def _warnings(dish: dict, conditions: list[str]) -> list[str]:
    return [
        w["reason_vi"]
        for c in conditions
        for w in load_rules()[c]["dish_rules"].get("warnings", [])
        if _hit(w, dish)
    ]


def _rank_key(dish: dict, conditions: list[str]) -> tuple:
    key = []
    n = dish["dinh_duong_uoc_tinh"]
    for c in conditions:
        for r in load_rules()[c]["dish_rules"].get("ranking", []):
            sign = 1 if r.get("order") == "asc" else -1
            if "whole_words" in r:
                key.append(-int(any(has_word(nfc(dish[r["field"]]), nfc(w)) for w in r["whole_words"])))
            elif "formula" in r:  # hiện chỉ có chất xơ trên 1000 kcal
                key.append(sign * n["fiber_g_estimate"] * 1000 / (n["calories_kcal"] or 1))
            else:
                key.append(sign * n[r["field"]])
    return tuple(key)


def _footer(conditions: list[str]) -> list[str]:
    notes = [load_rules()[c].get("safety", {}).get("disclaimer") for c in conditions]
    lines = ["", next((n for n in notes if n), DEFAULT_DISCLAIMER),
             "Số dinh dưỡng là ước tính, bếp chưa xác nhận."]
    if len(conditions) > 1:
        lines.append("Bạn có nhiều tình trạng cùng lúc, nên hỏi bác sĩ trước khi chọn món.")
        lines.append("Nếu bạn chỉ bị một bệnh, hãy nhắn rõ, ví dụ: “tôi chỉ bị mỡ máu”.")
    return lines


async def health_answer(client, question: str, history, *, allow_draft: bool) -> str | None:
    """Trả None nếu câu hỏi không liên quan sức khỏe (để pipeline cũ xử lý tiếp)."""
    past = " . ".join(t.content for t in history if t.role == "user")
    now = detect(question)
    active = conditions([t.content for t in history if t.role == "user"] + [question])
    if safety := _safety(question, active):
        return safety
    if not active or not (now or re.search(FOOD_TURN, nfc(question))):
        return None

    # Câu nối tiếp hỏi giá/đơn hàng thì trả cho pipeline cũ.
    if not now and re.search(r"giá|bao nhiêu tiền|đơn|giao|thanh toán", nfc(question)):
        return None

    everything = f"{past} . {question}"
    if "overweight" in active and _safety(past, []) == ED_MESSAGE:
        return ED_MESSAGE
    rules = load_rules()
    for name in active:
        if rules[name].get("dish_recommendation", {}).get("enabled") is False:
            return rules[name]["response_policy"]["message"]
    for scope, pattern in OUT_OF_SCOPE:
        if (scope is None or scope & set(active)) and re.search(pattern, nfc(everything)):
            return ("Trường hợp của bạn nằm ngoài phạm vi bộ gợi ý, nên mình không chọn món thay "
                    "được. Bạn hãy hỏi bác sĩ hoặc chuyên gia dinh dưỡng nhé.")
    names = ", ".join(rules[c]["display_name"].lower() for c in active)
    if not allow_draft and any(not rules[c].get("enabled_for_production") for c in active):
        return (f"Phần gợi ý món cho {names} đang chờ chuyên gia duyệt nên mình chưa tư vấn được. "
                "Bạn hãy hỏi bác sĩ hoặc chuyên gia dinh dưỡng nhé.")

    dishes = _knowledge()
    live = [item async for item in client.iter_all()
            if item.product_id in dishes and item.status.strip().upper() in AVAILABLE]
    q = plain(question)

    # 1) Khách hỏi về một món cụ thể (tên dài nhất khớp trong câu)
    asked = max((d["mon_goc"] for d in dishes.values() if has_word(q, plain(d["mon_goc"]))),
                key=len, default=None)
    if asked:
        variants = [d for d in dishes.values() if d["mon_goc"] == asked]
        level, reasons = min((evaluate(d, active) for d in variants), key=lambda r: LEVELS.index(r[0]))
        verdict = {
            "tranh": "nên **tránh**",
            "han_che": "nên **hạn chế**",
            "chua_du_du_lieu": "**chưa đủ dữ liệu** để đánh giá",
            "phu_hop": "**chưa thấy điểm cần tránh** theo bộ luật hiện có",
        }[level]
        reasons += [w for d in variants for w in _warnings(d, active)]
        lines = [f"Với {names}, món **{asked}**: {verdict}."]
        lines += [f"- {r}" for r in dict.fromkeys(reasons)]
        return "\n".join(lines + _footer(active))

    # 2) Gợi ý món
    filters = extract_filters(question)
    low, high = filters.get("min_price"), filters.get("max_price")
    if re.search(r"do uong|thuc uong|uong gi", q):
        wanted = ("Đồ uống",)
    elif re.search(r"trang mieng|do ngot", q):
        wanted = ("Tráng miệng",)
    else:
        wanted = None

    # Mọi khẩu phần của món gốc quyết định mức, kể cả khẩu phần đang hết hàng.
    verdicts = {}
    for d in dishes.values():
        level = evaluate(d, active)[0]
        old = verdicts.get(d["mon_goc"], "phu_hop")
        verdicts[d["mon_goc"]] = min(old, level, key=LEVELS.index)

    rows = []
    for item in live:
        d = dishes[item.product_id]
        in_category = d["danh_muc"] in wanted if wanted else d["danh_muc"] not in SWEETS
        in_price = (low is None or item.price >= low) and (high is None or item.price <= high)
        if in_category and in_price and verdicts[d["mon_goc"]] == "phu_hop":
            rows.append((item, d))
    if not rows:
        return "\n".join(
            [f"Với {names}, mình chưa tìm được món còn hàng nào đủ điều kiện để gợi ý."] + _footer(active)
        )

    limit = min(rules[c]["dish_rules"].get("max_results", 5) for c in active)
    lines, seen = [f"Gợi ý cho {names} (đang còn hàng):", ""], set()
    for item, d in sorted(rows, key=lambda r: (_rank_key(r[1], active), r[0].price)):
        if d["mon_goc"] in seen:
            continue
        seen.add(d["mon_goc"])
        n = d["dinh_duong_uoc_tinh"]
        note = _warnings(d, active)
        lines.append(
            f"- **{item.name}** — {format_price(item.price)} (khoảng {n['calories_kcal']} kcal, "
            f"đường bột {n['carbohydrates_g']}g, natri {n['sodium_mg']}mg)"
            + (f". Lưu ý: {', '.join(note).lower()}" if note else "")
        )
        if len(seen) == limit:
            break
    return "\n".join(lines + _footer(active))