"""Ghép N món theo TỔNG calo ("5 món tổng tầm 500 calo"). Số dinh dưỡng chỉ là ước tính.

Dị ứng không xử lý ở đây: allergy_answer trong rag_engine vẫn chạy trước.
"""

import re
import unicodedata
from dataclasses import dataclass, replace

from mb_02_embedding.app.rag.spoken_numbers import _WORDS, _parse
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.tools.dessert_search import wants_dessert, wants_drinks
from mb_02_embedding.app.rag.tools.nutrition_search import AVAILABLE, _knowledge
from mb_02_embedding.app.rag.utils import strip_accents

DEFAULT_COUNT, MAX_COUNT = 3, 8
_KCAL = r"(?:calo|calories?|kcal)"
_NUMBER = r"(\d{1,2}\.\d{3}|\d{2,5})"
_AFTER = re.compile(rf"{_NUMBER}\s*{_KCAL}\b")  # "500 calo"
_BEFORE = re.compile(
    rf"\b{_KCAL}\b\D{{0,25}}?{_NUMBER}(?!\s*(?:k|nghin|ngan|d)\b)"
)  # "calo tầm 500"


@dataclass
class Plan:
    count: int
    target: int
    low: int
    high: int
    protein_first: bool
    vegetarian: bool
    count_given: bool
    drinks: bool = False
    dessert: bool = False


# Câu nối tiếp chỉ gồm từ đệm và con số mới, vd "vậy thì 1000 calo thì sao", "3 món thôi".
_FOLLOWUP = re.compile(
    rf"(?:(?:\d{{1,2}} (?:mon|phan|suat)|\d{{3,5}}(?: ?{_KCAL})?|vay|the|con|neu|thi|la|sao|"
    r"doi|chon|tang|giam|len|xuong|thanh|tam|khoang|duoi|toi da|tren|toi thieu|tong|"
    r"nhe|a|di|thoi|cho|toi|minh|duoc|khong) )+"
)


def _window(text: str, target: int) -> tuple[int, int]:
    if re.search(r"\b(?:duoi|toi da|khong qua)\b", text):
        return 0, target
    if re.search(r"\b(?:tren|toi thieu|it nhat)\b", text):
        return target, round(target * 1.3)
    return round(target * 0.9), round(target * 1.1)


def _digits(text: str) -> str:
    """"năm món năm trăm calo" (giọng nói) -> "5 món 500 calo"."""
    out, run = [], []
    for token in [*unicodedata.normalize("NFC", text).lower().split(), ""]:
        if token in _WORDS:
            run.append(token)
            continue
        if run:
            value = _parse(run)
            out.extend([str(value)] if value is not None else run)
            run = []
        out.append(token)
    # "một nghìn calo" -> "1000 calo"; chỉ đổi khi ngay sau là calo, để không đụng giá tiền.
    return re.sub(
        r"\b(\d{1,2}) (?:nghìn|ngàn)(?= (?:calo|kcal))",
        lambda m: str(int(m[1]) * 1000),
        " ".join(out).strip(),
    )


def _full_plan(question: str) -> Plan | None:
    q = strip_accents(_digits(question))
    match = _AFTER.search(q) or _BEFORE.search(q)
    if not match:
        return None
    count = re.search(r"\b(\d{1,2}) (?:mon|phan|suat)\b", q)
    # Không nói số món thì chỉ nhận khi hỏi rõ về tổng/thực đơn, tránh giành câu hỏi về một món.
    if not count and not re.search(r"\b(?:tong|combo|thuc don|bua an)\b", q):
        return None
    target = int(match[1].replace(".", ""))
    low, high = _window(q[max(0, match.start() - 25) : match.end()], target)
    return Plan(
        count=int(count[1]) if count else DEFAULT_COUNT,
        target=target,
        low=low,
        high=high,
        protein_first=bool(re.search(r"\b(?:gym\w*|tang co|protein|dam|tap ta)\b", q)),
        vegetarian=bool(re.search(r"(?<!khong )\b(?:an chay|mon chay|do chay)\b", q)),
        count_given=bool(count),
        drinks=wants_drinks(question),
        dessert=wants_dessert(question),
    )


def _follow_up(question: str, previous: Plan) -> Plan | None:
    q = " ".join(strip_accents(_digits(question)).replace("?", " ").replace(",", " ").split())
    q = re.sub(r"(?<=\d)\.(?=\d{3})", "", q).strip(" .!")
    if not _FOLLOWUP.fullmatch(q + " "):
        return None
    count = re.search(r"\b(\d{1,2}) (?:mon|phan|suat)\b", q)
    kcal = re.search(r"\b(\d{3,5})\b", q)
    if not count and not kcal:
        return None
    changes: dict = {}
    if count:
        changes.update(count=int(count[1]), count_given=True)
    if kcal:
        target = int(kcal[1])
        low, high = _window(q, target)
        changes.update(target=target, low=low, high=high)
    return replace(previous, **changes)


def parse_plan(question: str, history=()) -> Plan | None:
    """Câu đầy đủ, hoặc câu nối tiếp ngay sau một yêu cầu ghép món."""
    if plan := _full_plan(question):
        return plan
    previous = None
    for turn in history:
        if turn.role == "user":
            # Khách chuyển sang chuyện khác thì quên yêu cầu cũ.
            previous = _full_plan(turn.content) or (
                    previous and _follow_up(turn.content, previous)
            )
    return _follow_up(question, previous) if previous else None


def _combos(groups: list[list], count: int, required: int = 0) -> dict[int, tuple]:
    """Quy hoạch động: với đúng `count` món khác nhau, mỗi tổng calo giữ tổ hợp nhiều đạm nhất."""
    best: list[dict[tuple[int, int], tuple]] = [{(0, 0): (0, ())}] + [{} for _ in range(count)]
    for group in groups:  # mỗi nhóm là các phiên bản của một món, chỉ chọn tối đa một
        for size in range(count - 1, -1, -1):
            for (kcal, mask), (protein, chosen) in list(best[size].items()):
                for item, info in group:
                    n = info["dinh_duong_uoc_tinh"]
                    total = kcal + n["calories_kcal"]
                    value = protein + n["protein_g"]
                    category = info["danh_muc"]
                    kind = ((1 if category == "Tráng miệng" else 0)
                            | (2 if category == "Đồ uống" else 0))
                    key = (total, mask | kind)
                    if key not in best[size + 1] or value > best[size + 1][key][0]:
                        best[size + 1][key] = (value, (*chosen, (item, info)))
    results = {}
    for (kcal, mask), value in best[count].items():
        if (mask & required) == required and (kcal not in results or value[0] > results[kcal][0]):
            results[kcal] = value
    return results


def _pick(combos: dict, plan: Plan) -> tuple | None:
    fit = [kcal for kcal in combos if plan.low <= kcal <= plan.high]
    if not fit:
        return None
    if plan.protein_first:
        kcal = max(fit, key=lambda k: (combos[k][0], -abs(k - plan.target)))
    else:
        kcal = min(fit, key=lambda k: (abs(k - plan.target), -combos[k][0]))
    return kcal, *combos[kcal]


def _render(picked: tuple) -> list[str]:
    kcal, protein, chosen = picked
    lines = [
        f"{i}. **{item.name}** — {format_price(item.price)} "
        f"(khoảng {info['dinh_duong_uoc_tinh']['calories_kcal']} kcal, "
        f"{info['dinh_duong_uoc_tinh']['protein_g']}g đạm)"
        for i, (item, info) in enumerate(chosen, 1)
    ]
    price = sum(item.price for item, _ in chosen)
    return lines + ["", f"Tổng: khoảng {kcal} kcal, {protein}g đạm, {format_price(price)}."]


async def meal_plan_answer(client, question: str, history=()) -> str | None:
    plan = parse_plan(question, history)
    if plan is None:
        return None
    if not 1 <= plan.count <= MAX_COUNT:
        return f"Mình ghép được từ 1 đến {MAX_COUNT} món mỗi lần. Bạn muốn chọn mấy món?"
    groups: dict[str, list] = {}
    async for item in client.iter_all():  # giá và tình trạng lấy trực tiếp
        info = _knowledge().get(item.product_id)
        if info is None or item.status.strip().upper() not in AVAILABLE:
            continue
        category = info["danh_muc"]
        if category == "Đồ uống" and not plan.drinks:
            continue
        if category == "Tráng miệng" and not plan.dessert:
            continue
        if plan.vegetarian and category != "Món chay":
            continue
        groups.setdefault(info["mon_goc"], []).append((item, info))

    pool = list(groups.values())
    note = "Số dinh dưỡng là ước tính theo khẩu phần giả định, không thay cho tư vấn chuyên môn."
    required = int(plan.dessert) | (int(plan.drinks) << 1)
    combos = _combos(pool, plan.count, required)
    if picked := _pick(combos, plan):
        head = f"Gợi ý {plan.count} món (đều còn hàng)"
        if not plan.count_given:
            head += " do bạn chưa nói số món"
        return "\n".join([head + ":", "", *_render(picked), "", note])

    if not combos:
        return "Mình chưa có đủ món còn hàng phù hợp. Bạn thử giảm số món nhé."
    lowest, highest = min(combos), max(combos)
    lines = [
        f"Mình chưa ghép được {plan.count} món với tổng khoảng {plan.target} kcal: "
        f"tổng của {plan.count} món chỉ nằm trong khoảng {lowest} đến {highest} kcal."
    ]
    # Đề xuất số món gần nhất với yêu cầu mà vẫn đạt mức calo.
    for count in sorted(range(1, MAX_COUNT + 1), key=lambda c: abs(c - plan.count)):
        if count != plan.count and (other := _pick(_combos(pool, count, required), plan)):
            lines += ["", f"Nếu chọn {count} món thì đạt được mức bạn muốn:", "", *_render(other)]
            break
    lines += ["", f"Nếu vẫn muốn {plan.count} món, bạn cần tổng từ khoảng {lowest} kcal.", "", note]
    return "\n".join(lines)
