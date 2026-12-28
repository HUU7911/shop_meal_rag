"""Ghép bữa ăn theo TỔNG tiền ("400k cho 4 người ăn tối").

Mỗi người một món chính khác nhau, thêm tối đa 2 món ăn kèm, chừa lại một phần ngân sách
cho phí giao hàng. Dị ứng không xử lý ở đây: allergy_answer trong rag_engine vẫn chạy trước.
"""

import re
from dataclasses import dataclass, replace

from mb_02_embedding.app.rag.query_processor import extract_filters
from mb_02_embedding.app.rag.spoken_numbers import normalize_spoken_prices
from mb_02_embedding.app.rag.tools.common import format_price
from mb_02_embedding.app.rag.tools.dessert_search import wants_dessert, wants_drinks
from mb_02_embedding.app.rag.tools.nutrition_search import AVAILABLE, _knowledge
from mb_02_embedding.app.rag.utils import strip_accents

MAX_PEOPLE = MAX_COUNT = 8
RESERVE = 0.1  # phần ngân sách chừa cho phí giao hàng; đặt 0 để dùng hết
MAIN = {"Cơm", "Món chính", "Món nước", "Ăn nhanh", "Ăn sáng", "Món nhẹ"}
BREAKFAST_MAIN = {"Ăn sáng", "Món nước", "Ăn nhanh"}
_BREAKFAST = re.compile(r"\b(?:an|bua|buoi) sang\b|\bsang (?:nay|mai)\b")
_LUNCH_DINNER = re.compile(
    r"\b(?:an|bua|buoi) (?:trua|toi|chieu)\b|\b(?:trua|toi|chieu) (?:nay|mai)\b"
)
_MONEY = re.compile(
    r"\b(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*(k|nghin|ngan|tr|trieu|d|vnd|dong)?"
    r"( ruoi)?(?!\w)"
)
_PEOPLE = re.compile(r"\b(\d{1,2}|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi) nguoi\b")
_COUNT = re.compile(r"\b(\d{1,2}) (?:mon|phan|suat)\b")
_WORDS = dict(zip("mot hai ba bon nam sau bay tam chin muoi".split(), range(1, 11), strict=True))
_EACH = re.compile(r"\b(?:moi|1|mot) nguoi\b|/ ?nguoi\b")
# Câu nối tiếp chỉ gồm từ đệm và con số, vd "vậy 300k thì sao", "6 người thì sao".
_FOLLOWUP = re.compile(
    r"(?:(?:\d[\d.,]*(?: ?(?:k|nghin|ngan|tr|trieu|d|vnd|dong))?(?: ruoi)?|nguoi|mon|phan|"
    r"suat|an|bua|buoi|sang|trua|chieu|nay|mai|vay|the|con|neu|thi|la|sao|doi|chon|tang|giam|len|xuong|thanh|tam|khoang|duoi|toi|"
    r"da|tong|moi|nhe|a|di|thoi|cho|minh|duoc|khong) )+"
)


@dataclass
class BudgetPlan:
    budget: int
    people: int | None
    count: int | None
    per_person: bool = False
    vegetarian: bool = False
    drinks: bool = False
    dessert: bool = False
    meal: str | None = None  # "sang" | "chinh" (trưa, tối) | None

    @property
    def total(self) -> int:
        return self.budget * (self.people or 1) if self.per_person else self.budget


def _clean(question: str) -> str:
    q = strip_accents(normalize_spoken_prices(question))
    return " ".join(re.sub(r"[?!,]", " ", q).split()).strip(" .")


def _meal_time(q: str) -> str | None:
    if _BREAKFAST.search(q):
        return "sang"
    return "chinh" if _LUNCH_DINNER.search(q) else None


def _money(q: str) -> int | None:
    for number, unit, half in _MONEY.findall(q):
        dotted = re.fullmatch(r"\d{1,3}(?:\.\d{3})+", number)
        if not unit and not dotted:
            continue  # "4 người", "2 món" không phải tiền
        value = float(number.replace(".", "") if dotted else number.replace(",", "."))
        if unit in ("tr", "trieu"):
            value = (value + (0.5 if half else 0)) * 1_000_000
        elif unit in ("k", "nghin", "ngan"):
            value *= 1_000
        return int(value)
    return None


def _people(q: str) -> int | None:
    # "mỗi người", "1 người 50k" là đơn giá, không phải số người ăn.
    for word in _PEOPLE.findall(re.sub(r"\b(?:moi|1|mot) nguoi\b", " ", q)):
        return int(word) if word.isdigit() else _WORDS[word]
    return None


def _full_plan(question: str) -> BudgetPlan | None:
    q = _clean(question)
    amount = _money(q)
    if not amount or re.search(r"\b(?:ship|phi|giam gia|ma giam|don hang|calo|kcal)\b", q):
        return None
    people, count = _people(q), _COUNT.search(q)
    if (not people and not count and re.search(r"\bmon (?:gi|nao)\b", q)
            and extract_filters(question).get("max_price") is not None):
        return None
    combo = re.search(r"\b(?:tong|combo|thuc don|mam com)\b", q)
    meal = "bua" in q.split() and amount >= 150_000
    if not (people or combo or meal):
        return None  # "cơm dưới 50k" vẫn đi luồng tìm món theo giá
    return BudgetPlan(
        budget=amount,
        people=people,
        count=int(count[1]) if count else None,
        per_person=bool(_EACH.search(q)),
        vegetarian=bool(re.search(r"(?<!khong )\b(?:an chay|mon chay|do chay)\b", q)),
        drinks=wants_drinks(question),
        dessert=wants_dessert(question),
        meal=_meal_time(q),
    )


def _follow_up(question: str, previous: BudgetPlan) -> BudgetPlan | None:
    q = _clean(question)
    if not _FOLLOWUP.fullmatch(q + " "):
        return None
    changes: dict = {}
    if amount := _money(q):
        changes.update(budget=amount, per_person=bool(_EACH.search(q)))
    if people := _people(q):
        changes["people"] = people
    if count := _COUNT.search(q):
        changes["count"] = int(count[1])
    if meal := _meal_time(q):
        changes["meal"] = meal
    return replace(previous, **changes) if changes else None


def parse_budget_plan(question: str, history=()) -> BudgetPlan | None:
    if plan := _full_plan(question):
        return plan
    previous = None
    for turn in history:
        if turn.role == "user":
            previous = _full_plan(turn.content) or (
                    previous and _follow_up(turn.content, previous)
            )
    return _follow_up(question, previous) if previous else None


def _best(
    groups: list[list], mains: int, sides: int, limit: int, required: int = 0
) -> tuple | None:
    """Quy hoạch động: đúng số món chính/món kèm, không vượt `limit`.

    Ưu tiên nhiều món đúng bữa nhất, sau đó mới đến tổng tiền cao nhất.
    """
    states: dict[tuple[int, int, int], dict[int, tuple]] = {(0, 0, 0): {0: (0, ())}}
    for group in groups:  # các phiên bản của một món: chọn tối đa một
        added: list = []
        for (m, s, mask), totals in states.items():
            for item, is_main, preferred, kind in group:
                key = (m + is_main, s + (not is_main), mask | kind)
                if key[0] > mains or key[1] > sides:
                    continue
                for cost, (score, chosen) in totals.items():
                    if cost + item.price <= limit:
                        value = (score + preferred, (*chosen, item))
                        added.append((key, int(cost + item.price), value))
        for key, cost, value in added:
            totals = states.setdefault(key, {})
            if cost not in totals or value[0] > totals[cost][0]:
                totals[cost] = value
    totals = {}
    for (m, s, mask), values in states.items():
        if m == mains and s == sides and (mask & required) == required:
            for cost, value in values.items():
                if cost not in totals or value[0] > totals[cost][0]:
                    totals[cost] = value
    if not totals:
        return None
    cost = max(totals, key=lambda c: (totals[c][0], c))
    return cost, totals[cost][1]


async def budget_plan_answer(client, question: str, history=()) -> str | None:
    plan = parse_budget_plan(question, history)
    if plan is None:
        return None
    if plan.people and not 1 <= plan.people <= MAX_PEOPLE:
        return f"Mình ghép được cho tối đa {MAX_PEOPLE} người. Bạn chia nhóm giúp mình nhé."
    if plan.count is not None and not 1 <= plan.count <= MAX_COUNT:
        return f"Mình ghép được từ 1 đến {MAX_COUNT} món mỗi lần. Bạn muốn chọn mấy món?"

    groups: dict[str, list] = {}
    async for item in client.iter_all():  # giá và tình trạng lấy trực tiếp
        info = _knowledge().get(item.product_id)
        if info is None or item.status.strip().upper() not in AVAILABLE or item.price <= 0:
            continue
        category = info["danh_muc"]
        if category == "Đồ uống" and not plan.drinks:
            continue
        if category == "Tráng miệng" and not plan.dessert:
            continue
        if plan.vegetarian and category != "Món chay":
            continue
        mains_of_meal = BREAKFAST_MAIN if plan.meal == "sang" else MAIN
        if not plan.vegetarian:
            # Trưa/tối không gợi ý món ăn sáng; bữa sáng chỉ lấy món chính hợp buổi sáng.
            if plan.meal == "chinh" and category == "Ăn sáng":
                continue
            if plan.meal == "sang" and category in MAIN - BREAKFAST_MAIN:
                continue
        is_main = plan.vegetarian or category in mains_of_meal
        preferred = plan.meal == "sang" and category == "Ăn sáng"
        kind = (1 if category == "Tráng miệng" else 0) | (2 if category == "Đồ uống" else 0)
        groups.setdefault(info["mon_goc"], []).append((item, is_main, preferred, kind))
    pool = list(groups.values())

    people = plan.people or 1
    if plan.count:
        mains = min(plan.count, people)
        options = [(mains, plan.count - mains), (plan.count, 0)]
    elif plan.vegetarian:
        options = [(n, 0) for n in range(max(people, 2), 0, -1)]
    else:
        most = max(1 if people == 1 else 2, int(plan.dessert) + int(plan.drinks))
        options = [(people, s) for s in range(most, -1, -1)]

    # Thử chừa tiền giao hàng trước; ngân sách quá sít thì mới dùng hết.
    limits = [int(plan.total * (1 - RESERVE)), plan.total]
    attempts = ((mains, sides, limit) for limit in limits for mains, sides in options)
    for mains, sides, limit in attempts:
        if found := _best(pool, mains, sides, limit, int(plan.dessert) | (int(plan.drinks) << 1)):
            cost, chosen = found
            break
    else:
        if plan.dessert or plan.drinks:
            return (
                "Mình chưa ghép được bữa ăn đủ các loại món bạn yêu cầu trong ngân sách. "
                "Bạn thử tăng ngân sách hoặc điều chỉnh yêu cầu nhé."
            )
        cheapest = sorted(min(i.price for i, *_ in g) for g in pool if any(m for _, m, _, _ in g))
        need = plan.count or people
        if len(cheapest) < need:
            return "Mình chưa có đủ món còn hàng cho yêu cầu này. Bạn thử giảm số món nhé."
        return (
            f"Với {format_price(plan.total)}, mình chưa ghép được {need} món: "
            f"cần ít nhất khoảng {format_price(sum(cheapest[:need]))}. "
            "Bạn muốn tăng ngân sách hay giảm số món?"
        )

    title = f"Gợi ý cho {plan.people} người" if plan.people else "Gợi ý bữa ăn"
    lines = [f"{title} với ngân sách {format_price(plan.total)} (đều còn hàng):", ""]
    lines += [
        f"{i}. **{item.name}** — {format_price(item.price)}" for i, item in enumerate(chosen, 1)
    ]
    lines += ["", f"Tổng: {format_price(cost)}, còn dư {format_price(plan.total - cost)}."]
    lines += ["Giá món chưa bao gồm phí giao hàng."]
    return "\n".join(lines)
