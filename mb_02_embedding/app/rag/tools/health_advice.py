"""Tư vấn chọn món theo tình trạng sức khỏe, chạy đúng luật trong data/documents/health_rules/.

Không dùng LLM: mỗi gợi ý truy được về luật. Luật bản nháp (enabled_for_production=false) chỉ
chạy khi đặt biến môi trường HEALTH_ADVICE_ALLOW_DRAFT=true; câu cảnh báo cấp cứu luôn chạy.
"""

import json
import operator
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from mb_01_api.app.core.config import Settings
from mb_02_embedding.app.rag.query_processor import extract_filters
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.tools.nutrition_search import AVAILABLE, _knowledge
from mb_02_embedding.app.rag.utils import strip_accents

RULES_DIR = Path("data/documents/health_rules")
LEVELS = ["tranh", "han_che", "chua_du_du_lieu", "phu_hop"]  # chặt nhất đứng trước
SWEET_CATEGORIES = {"Đồ uống", "Tráng miệng"}
_OPERATORS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}
_DISCLAIMER = "Đây là gợi ý tham khảo, không thay cho tư vấn của bác sĩ. Số dinh dưỡng là ước tính."
_EMERGENCY = "Đây có thể là tình huống cấp cứu. Bạn hãy gọi 115 hoặc đến cơ sở y tế gần nhất ngay."

_ASKS_FOOD = re.compile(
    r"\b(?:an gi|uong gi|mon gi|mon nao|goi y|tu van|chon|nen an|do ngot|trang mieng|do uong|"
    r"thuc don|combo|nguoi an|cho \d+ nguoi|bua (?:sang|trua|toi|an)|duoc khong|an duoc)\b"
)
_OUT_OF_SCOPE = re.compile(
    r"\b(?:mang thai|co bau|ba bau|cho con bu|thai ky|tre em|em be|be nha|con toi|con minh|"
    r"tre \d+ tuoi|tiem insulin|tip 1|type 1|con gut|gut cap|suy tim|benh gan|xo gan)\b"
)
_NEGATED = r"(?:khong (?:bi|mac|co)|chua bi|het) (?:benh )?$"


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def _has(text: str, words) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(_norm(w))}(?!\w)", text) for w in words)


@cache
def rules() -> dict[str, dict]:
    loaded = {}
    for path in sorted(RULES_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        loaded[data["health_condition"]] = data
    return loaded


def conditions_in(text: str) -> list[str]:
    q = strip_accents(text)
    found = []
    for name, rule in rules().items():
        for keyword in rule["triggers"]["keywords"]:
            match = re.search(rf"(?<!\w){re.escape(strip_accents(keyword))}(?!\w)", q)
            if match and not re.search(_NEGATED, q[: match.start()]):
                found.append(name)
                break
    return found


def _urgent(question: str, conditions: list[str]) -> str | None:
    """Triệu chứng nguy hiểm: trả lời ngay, không gợi ý món, kể cả khi luật còn là bản nháp."""
    text = _norm(question).replace("ngất ngây", "")
    plain = strip_accents(text)

    def said(words):
        # Cụm nhiều từ so cả bản không dấu; từ đơn phải đúng dấu để tránh nhầm.
        return _has(text, words) or _has(plain, [strip_accents(w) for w in words if " " in w])

    for name, rule in rules().items():
        safety = rule.get("safety", {})
        if said(safety.get("hypoglycemia_keywords", [])) and (
                name in conditions or said(["hạ đường huyết", "tụt đường"])
        ):
            severe = said(safety.get("emergency_keywords", []))
            extra = safety["emergency_message"] if severe else ""
            return f"{extra} {safety['hypoglycemia_message']}".strip()
    for name, rule in rules().items():
        safety = rule.get("safety", {})
        if said(safety.get("emergency_keywords", [])):
            return _EMERGENCY
        if said(safety.get("eating_disorder_keywords", [])):
            return (
                "Mình lo cho bạn nên sẽ không gợi ý món giảm cân lúc này. Bạn đang thấy trong "
                "người thế nào? Bạn nên trao đổi sớm với bác sĩ hoặc chuyên gia dinh dưỡng."
            )
        # "sốt" còn là nước sốt, nên chỉ nhận khi nói về người.
        urgent = [w for w in safety.get("urgent_keywords", []) if w != "sốt"]
        fever = re.search(r"(?:bị|đang|kèm|lên cơn) sốt|sốt cao", text)
        if name in conditions and (said(urgent) or fever):
            return safety["urgent_message"]
    return None


@dataclass
class HealthRequest:
    question: str
    conditions: list[str]
    urgent: str | None = None
    explicit_type2: bool = False


def health_request(question: str, history=()) -> HealthRequest | None:
    current = conditions_in(question)
    earlier = [c for t in history if t.role == "user" for c in conditions_in(t.content)]
    conditions = list(dict.fromkeys(current + earlier))
    type2_pattern = re.compile(
        r"\b(?:tieu duong|dai thao duong|dtd)\s*(?:tip|typ|type|loai)\s*2\b"
    )
    statements = [question, *(t.content for t in history if t.role == "user")]
    explicit_type2 = any(
        match and not re.search(_NEGATED, strip_accents(text)[:match.start()])
        for text in statements
        if (match := type2_pattern.search(strip_accents(text)))
    )
    if urgent := _urgent(question, conditions):
        return HealthRequest(question, conditions, urgent, explicit_type2)
    # Đã khai bệnh trước đó thì mọi lần xin gợi ý sau đều phải theo bệnh đó.
    if current or (earlier and _ASKS_FOOD.search(strip_accents(question))):
        return HealthRequest(question, conditions, explicit_type2=explicit_type2)
    return None


def _value(formula: str, info: dict) -> float | None:
    n = info["dinh_duong_uoc_tinh"]
    formula = formula.replace("dinh_duong_uoc_tinh.", "").replace(" ", "")
    if formula in ("fat_ratio", "fat_g*9/calories_kcal"):
        return n["fat_g"] * 9 / n["calories_kcal"]
    if formula == "fiber_g_estimate*1000/calories_kcal":
        return n["fiber_g_estimate"] * 1000 / n["calories_kcal"]
    if formula not in n:
        raise ValueError(f"Công thức chưa hỗ trợ: {formula}")
    return n[formula]


def _matches(rule: dict, info: dict) -> bool:
    if "categories" in rule and info["danh_muc"] not in rule["categories"]:
        return False
    if "formula" in rule:
        return _OPERATORS[rule["operator"]](_value(rule["formula"], info), rule["value"])
    if "contains_any" in rule and set(info.get(rule["field"]) or []) & set(rule["contains_any"]):
        return True
    fields = rule.get("fields", [])
    text = _norm(" ".join(str(info.get(f) or "") for f in fields))
    return _has(text, rule.get("whole_words", []))


def evaluate(info: dict, condition: str) -> tuple[str, list[str], list[str]]:
    """Mức của một món với một bệnh: (mức, lý do, lưu ý)."""
    dish = rules()[condition]["dish_rules"]
    hits = [r for r in dish["rules"] if _matches(r, info)]
    required = dish.get("required_fields", [])
    if isinstance(required, dict):
        exempt = info["danh_muc"] in required.get("except_categories", [])
        required = [] if exempt else required["fields"]
    elif info["danh_muc"] in SWEET_CATEGORIES:
        required = []
    levels = [r["level"] for r in hits]
    if any(not info.get(f) for f in required):
        levels.append(dish.get("on_missing", "chua_du_du_lieu"))
    level = min(levels, key=LEVELS.index, default="phu_hop")
    reasons = [r["reason_vi"] for r in hits if r["level"] == level]
    warnings = [w["reason_vi"] for w in dish.get("warnings", []) if _matches(w, info)]
    return level, reasons, warnings


def _combined(info: dict, conditions: list[str]) -> tuple[str, list[str], list[str]]:
    results = [evaluate(info, c) for c in conditions]
    level = min((r[0] for r in results), key=LEVELS.index)
    reasons = [x for r in results if r[0] == level for x in r[1]]
    warnings = [x for r in results for x in r[2]]
    return level, list(dict.fromkeys(reasons)), list(dict.fromkeys(warnings))


def _rank_key(info: dict, conditions: list[str], price: float) -> tuple:
    key: list = []
    for condition in conditions:
        for rank in rules()[condition]["dish_rules"].get("ranking", []):
            if "whole_words" in rank:
                key.append(not _has(_norm(info[rank["field"]]), rank["whole_words"]))
            else:
                value = _value(rank.get("formula") or rank["field"], info)
                key.append(value if rank["order"] == "asc" else -value)
    return (*key, price)


def _numbers(info: dict) -> str:
    n = info["dinh_duong_uoc_tinh"]
    return (
        f"khoảng {n['calories_kcal']} kcal, {n['carbohydrates_g']}g tinh bột, "
        f"{n['fat_g']}g béo, {n['sodium_mg']} mg natri"
    )


async def health_answer(client, request: HealthRequest) -> str:
    if request.urgent:
        return request.urgent
    found = [rules()[c] for c in request.conditions]
    names = ", ".join(r["display_name"].lower() for r in found)
    for rule in found:
        if rule.get("dish_recommendation", {}).get("enabled") is False:
            return rule["response_policy"]["message"]
    q = strip_accents(request.question)
    if _OUT_OF_SCOPE.search(q):
        return (
            "Trường hợp này mình chưa thể gợi ý món một cách an toàn. "
            "Bạn hãy hỏi bác sĩ hoặc chuyên gia dinh dưỡng."
        )
    draft = not all(r.get("enabled_for_production") for r in found)
    # Settings đọc cả biến môi trường lẫn file .env.
    if draft and not Settings().health_advice_allow_draft:
        return (
            f"Phần tư vấn món cho {names} đang chờ chuyên gia duyệt nên mình chưa gợi ý được. "
            "Bạn hãy hỏi bác sĩ hoặc chuyên gia dinh dưỡng."
        )

    if "type2_diabetes" in request.conditions and not request.explicit_type2:
        return (
            "Bạn chưa nói rõ loại tiểu đường. Mình chưa thể áp dụng quy tắc dành cho típ 2 "
            "khi chưa xác định được loại bệnh. Bạn hãy trao đổi với bác sĩ hoặc chuyên gia "
            "dinh dưỡng để chọn món phù hợp."
        )

    variants: dict[str, list] = {}
    async for item in client.iter_all():  # giá và tình trạng lấy trực tiếp
        if info := _knowledge().get(item.product_id):
            variants.setdefault(info["mon_goc"], []).append((item, info))

    asked = _norm(request.question)
    named = [name for name in variants if _has(asked, [name])]
    if "do ngot" in q or "trang mieng" in q:
        wanted = {"Tráng miệng"}
    elif "do uong" in q or "uong gi" in q:
        wanted = {"Đồ uống"}
    else:
        wanted = None
    maximum = extract_filters(request.question).get("max_price")

    judged = []
    for name, group in variants.items():
        category = group[0][1]["danh_muc"]
        if named:
            if name not in named:
                continue
        elif (category not in wanted) if wanted else (category in SWEET_CATEGORIES):
            continue
        # Một món gốc lấy mức chặt nhất trong mọi khẩu phần.
        results = [_combined(info, request.conditions) for _, info in group]
        level, reasons, warnings = min(results, key=lambda r: LEVELS.index(r[0]))
        stock = [
            (i, info)
            for i, info in group
            if i.status.strip().upper() in AVAILABLE and (maximum is None or i.price <= maximum)
        ]
        if not stock and not named:
            continue
        item, info = min(
            stock or group, key=lambda x: _rank_key(x[1], request.conditions, x[0].price)
        )
        judged.append((level, _rank_key(info, request.conditions, item.price), item, info,
                       reasons, warnings))

    labels = {
        "tranh": "nên tránh",
        "han_che": "nên ăn hạn chế",
        "chua_du_du_lieu": "chưa đủ dữ liệu để đánh giá",
        "phu_hop": "có thể chọn",
    }
    footer = ["", _DISCLAIMER]
    if draft:
        footer.append("Luật đang là bản nháp, chưa được chuyên gia duyệt.")
    footer.append("Nếu bạn còn bệnh khác hoặc đang dùng thuốc, hãy hỏi bác sĩ trước.")
    if any(j[3].get("che_bien") and "món nước" in j[3]["che_bien"] for j in judged):
        footer.append("Với món nước, bạn nên hạn chế uống nước dùng.")

    def line(n, entry):
        level, _, item, info, reasons, warnings = entry
        notes = reasons + [w for w in warnings if w not in reasons]
        note = f" Lưu ý: {', '.join(notes).lower()}." if notes else ""
        return f"{n}. **{item.name}** — {format_price(item.price)} ({_numbers(info)}).{note}"

    if named:
        lines = [f"Với {names}:", ""]
        lines += [f"- **{j[3]['mon_goc']}**: {labels[j[0]]}." for j in judged]
        lines += [""] + [line(n, j) for n, j in enumerate(judged, 1)]
        return "\n".join(lines + footer)

    limit = min(r["dish_rules"].get("max_results", 5) for r in found)
    ranked = sorted(judged, key=lambda j: (LEVELS.index(j[0]), j[1]))
    good = [j for j in ranked if j[0] == "phu_hop"][:limit]
    head = f"Với {names}, bạn có thể tham khảo (đều còn hàng):"
    if not good:
        good = [j for j in ranked if j[0] == "han_che"][:limit]
        head = f"Với {names}, chưa có món phù hợp hoàn toàn. Các món dưới đây chỉ nên ăn hạn chế:"
    if not good:
        head = f"Mình chưa tìm được món phù hợp với {names} trong thực đơn hiện có."
        avoid = [f"- {j[3]['mon_goc']}: {', '.join(j[4]).lower()}." for j in ranked][:limit]
        if avoid:
            head += " Những món bạn hỏi đều nên tránh:"
        return "\n".join([head, "", *avoid, *footer])
    return "\n".join([head, "", *(line(n, j) for n, j in enumerate(good, 1)), *footer])
