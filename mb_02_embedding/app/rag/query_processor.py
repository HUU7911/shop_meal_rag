"""Chuẩn hóa câu hỏi + viết lại thành câu hỏi ĐỘC LẬP theo lịch sử + trích bộ lọc có cấu trúc.

Chủ sở hữu: Member 02 (ChatService chỉ truyền history, không tự rewrite).

Bộ lọc trích bằng LUẬT (rẻ, dễ test, không tốn LLM):
  max_price / min_price (VND)  : "dưới 50k" (=49.999, loại mốc), "tối đa 50.000đ" (=50.000),
  "từ 30k đến 50k", "trên 1,5tr"
                                 – giá trị luôn là cận ĐÃ BAO GỒM mốc, nên so sánh bằng <= / >=
  order_id                     : "đơn #123", "mã đơn 4567"
  category                     : TẮT mặc định (CATEGORY_KEYWORDS rỗng) – điền khi đã có danh
  mục thật
                                 từ Product Service, nếu không filter sai sẽ loại hết kết quả.
Rewrite bằng LLM chỉ chạy khi có lịch sử VÀ câu hỏi trông như câu nối tiếp ("còn món nào rẻ hơn?").
Không có LLM: câu có dấu hiệu nối tiếp rõ ràng được NỐI vào sau câu hỏi trước của khách (chỉ
nhớ 1 lượt gần nhất).
"""

import logging
import re
from dataclasses import dataclass, field
from itertools import pairwise

from mb_02_embedding.app.embedding.text_normalizer import normalize_text
from mb_02_embedding.app.rag.intent_router import GREETING, OFF_TOPIC
from mb_02_embedding.app.rag.spoken_numbers import normalize_spoken_prices
from mb_02_embedding.app.rag.types import HistoryTurn
from mb_02_embedding.app.rag.utils import extract_order_id, has_phrase, strip_accents

log = logging.getLogger("app.rag.query")

# {"cụm không dấu": "MÃ_DANH_MỤC"} – ví dụ {"com": "RICE", "do uong": "DRINK"}. Điền sau khi
# chốt danh mục.
CATEGORY_KEYWORDS: dict[str, str] = {}

_NUM = r"(\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*(k|nghin|ngan|tr|trieu|d|vnd|dong)?"
_MAX = re.compile(rf"(?<!\w)(duoi|toi da|khong qua|nho hon|re hon|it hon|<=|<)\s*{_NUM}")
_MIN = re.compile(rf"(?<!\w)(tren|toi thieu|lon hon|it nhat|>=|>)\s*{_NUM}")
# "dưới/rẻ hơn/trên/lớn hơn" là so sánh CHẶT (loại mốc); "tối đa/tối thiểu/không quá/ít nhất"
# thì gồm mốc.
_STRICT = {"duoi", "nho hon", "re hon", "it hon", "<", "tren", "lon hon", ">"}
_RANGE = re.compile(rf"(?<!\w)tu\s*{_NUM}\s*(?:den|toi|-)\s*{_NUM}")
_BUDGET_UNIT = r"(?:k|nghin|ngan|tr|trieu|d|vnd|dong)"
_BUDGET = re.compile(
    rf"(?<!\w)(?:co|ngan sach|trong tam|tam gia|tam|khoang)\s*"
    rf"(?:(\d{{1,3}}(?:\.\d{{3}})+)\s*({_BUDGET_UNIT})?|(\d+(?:[.,]\d+)?)\s*({_BUDGET_UNIT}))(?=\W|$)"
)

# Chỉ áp dụng cho câu ngân sách độc lập. Không nhận số đơn, phí ship hay mã giảm giá.
_HUNGRY = r"(?:dang )?doi(?: bung)?(?: qua| wa| ghe| roi)?"
_MENU_BUDGET = re.compile(
    rf"(?:{_HUNGRY},? )?"
    r"(?:(?:toi|minh|em|vi|vi toi|vi minh) )?(?:chi )?"
    r"(?:(?:thuc don )?(?:con )?mon (?:gi|nao) )?"
    r"(?:(?:khong )?co |con |ngan sach (?:la )?|toi da |tam |khoang |"
    r"(?:voi )?(?:muc |tam )?gia )?(?:dung )?"
    r"(?:(?:mon )?(?P<dish>com(?: ga| bo| tam)?|bun|pho|chao|banh mi|tra sua|do uong) )?"
    r"(?P<strict>duoi )?"
    r"(?P<number>\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*"
    rf"(?:(?P<unit>{_BUDGET_UNIT})|(?<=\.\d{{3}}))"  # "50.000" không cần đơn vị
    r"(?: (?:thoi|do lai|tro xuong|a|ha|nhi|nhe|co khong|khong|thi|voi|"
    r"(?:co |mua |an )(?:duoc )?(?:mon )?(?:gi|nao)(?: khong)?|mon (?:gi|nao)(?: khong)?))*"
    rf"(?:(?:, ?| )(?:ma )?{_HUNGRY})?"
)


def menu_budget(question: str) -> re.Match | None:
    text = " ".join(strip_accents(question).strip(" ?!.,").split())
    return _MENU_BUDGET.fullmatch(text)


_MENU_LISTING = re.compile(
    r"(?:(?:(?:(?:cho (?:toi|minh|em)|toi muon|minh muon) )?xem )?"
    r"(?:menu|thuc don)(?: (?:hom nay|bua nay|nay|hien tai))?"
    r"(?: (?:la gi|(?:co|con|gom) (?:nhung )?(?:mon )?(?:gi|nao)))?"
    r"|(?:hom nay|bua nay) (?:quan |shop meal )?(?:co|con) (?:nhung )?(?:mon )?(?:gi|nao)"
    r"|(?:hom nay|bua nay) (?:quan |shop meal )?(?:ban|phuc vu) (?:nhung )?mon (?:gi|nao)"
    r"|mon an (?:hom nay|bua nay) (?:co|con) (?:gi|nao)"
    r"|goi y (?:cho (?:minh|toi|em) )?(?:vai |mot vai |mot so )?"
    r"mon (?:an )?(?:ngon )?(?:o shop meal)?)"
    r"(?: (?:voi|nhe|a|nhi|ha))?"
)

_DISH_LIST_WITH_PRICE = re.compile(
    r"(?:quan |shop meal )?(?:co|con) (?:mon )?(?P<dish>mi|bun|pho|chao|com) "
    r"(?:khong )?(?:va )?gia bao nhieu"
)
_DRINK_LIST = re.compile(
    r"(?:quan |shop |shop meal )?(?:co |con |xem |cho (?:toi|minh|em) xem )?"
    r"(?:nhung |cac )?(?:loai )?(?:do uong|nuoc uong|thuc uong)"
    r"(?: (?:nao|gi))?(?: (?:duoi|toi da|khong qua) \d+(?:[.,]\d+)? ?(?:k|nghin|ngan|dong|d))?"
    r"(?: khong)?"
)


_FOLLOWUP_START = ("con", "vay", "the", "thi", "va", "nhung", "roi", "ma")
_FOLLOWUP_WORDS = ["do", "nay", "kia", "ay", "no", "tren", "vua roi"]

_REWRITE_SYSTEM = (
    "Bạn viết lại câu hỏi của khách hàng Shop Meal "
    "thành MỘT câu hỏi đầy đủ, độc lập, bằng tiếng Việt, "
    "dựa trên lịch sử hội thoại. Giữ nguyên ý, không trả lời câu hỏi, không thêm thông tin mới. "
    "Nếu câu hỏi đã đầy đủ thì giữ nguyên. Chỉ trả về đúng câu hỏi đã viết lại, trên một dòng."
)


@dataclass
class ProcessedQuery:
    original: str
    standalone: str
    filters: dict = field(default_factory=dict)
    rewritten: bool = False
    carried_over: str | None = None  # câu hỏi trước được NỐI vào (chỉ chế độ không LLM)
    selected_name: str | None = None
    product_reference: str | None = None  # câu hỏi gốc khi khách hỏi giá/tồn kho của "món này"
    budget_dish: str | None = None  # "" tìm toàn thực đơn, None dùng luồng thông thường
    menu_listing: bool = False
    missing_selection: bool = False


def to_vnd(number: str, unit: str | None) -> int:
    """'50','k' -> 50000 ; '50.000','' -> 50000 ; '1,5','tr' -> 1500000 ; '50',None -> 50000
    (giả định nghìn)."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", number):
        value = float(number.replace(".", ""))
    else:
        value = float(number.replace(",", "."))
    if unit in ("k", "nghin", "ngan"):
        value *= 1_000
    elif unit in ("tr", "trieu"):
        value *= 1_000_000
    elif unit in (None, "") and value < 1_000:
        value *= 1_000  # "dưới 50" gần như chắc chắn là 50 nghìn
    return int(round(value))


def extract_filters(question: str) -> dict:
    if budget := menu_budget(question):
        strict = 1 if budget["strict"] else 0  # "dưới 50k" không tính mốc 50.000
        return {"max_price": to_vnd(budget["number"], budget["unit"]) - strict}
    q = strip_accents(question)
    filters: dict = {}
    if m := _RANGE.search(q):
        n1, u1, n2, u2 = m.groups()
        filters["min_price"], filters["max_price"] = to_vnd(n1, u1 or u2), to_vnd(n2, u2)
    else:
        if m := _MAX.search(q):
            kw, number, unit = m.groups()
            filters["max_price"] = to_vnd(number, unit) - (1 if kw in _STRICT else 0)
        if m := _MIN.search(q):
            kw, number, unit = m.groups()
            filters["min_price"] = to_vnd(number, unit) + (1 if kw in _STRICT else 0)
    if "max_price" not in filters and "min_price" not in filters:
        if m := _BUDGET.search(q):
            n1, u1, n2, u2 = m.groups()
            filters["max_price"] = to_vnd(n1 or n2, u1 or u2)
    if order_id := extract_order_id(question):
        filters["order_id"] = order_id
    for phrase, code in CATEGORY_KEYWORDS.items():
        if has_phrase(q, [phrase]):
            filters["category"] = code
            break
    return filters


_PRICE_COMPARATORS = {
    ("duoi",),
    ("tren",),
    ("toi", "da"),
    ("toi", "thieu"),
    ("khong", "qua"),
    ("nho", "hon"),
    ("lon", "hon"),
    ("re", "hon"),
    ("it", "hon"),
    ("it", "nhat"),
    ("tu",),
    ("den",),
    ("khoang",),
}
_PRICE_UNITS = {"nghin", "ngan", "k", "tr", "trieu", "d", "dong", "vnd"}
_NUMBER_TOKEN = re.compile(r"^\d[\d.,]*(?:k|tr|d|vnd|nghin|ngan|trieu)?$")
# Từ đệm KHÔNG thể là một phần tên món/danh mục. Các từ mơ hồ (tôi/tỏi, bao/bánh bao, la/lá
# lốt, nha/cơm nhà, gia/gia vị,
# không/"không cay", còn/het) KHÔNG nằm ở đây mà chỉ bị bỏ khi VỊ TRÍ cho thấy là từ đệm (xem
# _is_filler):
# bỏ nhầm một chữ của tên món làm hỏng truy xuất, còn giữ lại một từ đệm chỉ làm điểm rerank
# giảm nhẹ.
_FILLER = {
    "co",
    "nao",
    "gi",
    "cho",
    "minh",
    "xem",
    "muon",
    "shop",
    "giup",
    "nhe",
    "oi",
    "duoc",
    "hang",
    "tien",
    "voi",
    "va",
    "nhung",
    "cac",
}


def _is_filler(plain: list[str], i: int) -> bool:
    token, nxt = plain[i], plain[i + 1] if i + 1 < len(plain) else None
    if token in _FILLER:
        return True
    return (
            (token == "quan" and i == 0 and nxt in {"co", "con", "ban"})
            or
            (token == "khong" and nxt is None)  # "...không?" cuối câu, khác "món không cay"
            or (
                    token == "toi" and nxt in {"co", "muon", "can", "thich"}
            )  # "tôi có/muốn..." (giữ "cho tôi xem", "xào tỏi")
            or (
                    token == "gia"
                    and (
                            nxt is None
                            or nxt in {"bao", "nhieu", "tien", "nao", "sao"}  # khác "gia vị"
                            or ("bao", "nhieu") in pairwise(plain)
                    )
            )  # "giá trà đào bao nhiêu"
            or (token == "bao" and nxt == "nhieu")  # khác "bánh bao"
            or (token == "nhieu" and i > 0 and plain[i - 1] == "bao")
            or (token in {"con", "het"} and nxt == "hang")  # "còn/hết hàng"
            or (token == "sao" and (nxt is None or plain[i - 1 : i] == ["gia"]))  # "giá sao"
            or (
                    token == "loai"
                    and (nxt == "nao" or plain[i - 1 : i] in (["nhung"], ["cac"], ["may"]))
            )  # "có những loại nào"
            or (token == "tim" and i == 0)
    )  # "tìm ..." đầu câu, khác "tim heo"


def semantic_query(question: str) -> str:
    """Phần NỘI DUNG của câu hỏi sản phẩm: bỏ điều kiện giá, từ hỏi tồn kho và từ đệm.

    "Có trà đào nào dưới 50 nghìn không?" -> "trà đào". Không còn gì sau khi bỏ -> trả câu gốc.
    Vì sao: cross-encoder chấm câu có điều kiện giá rất thấp dù món đúng (đo thực tế: câu trên
    0.024, còn "trà đào"
    0.989) nên món đúng bị loại ở ngưỡng. Giá/tồn kho không cần cho truy xuất: product_search
    lọc theo giá THẬT và lấy
    trạng thái live. Ưu tiên giữ chữ khi không chắc để không làm mất từ trong tên món (tỏi,
    bánh bao, lá lốt...).
    """
    original = question.split()
    plain = [strip_accents(t.lower()).strip("?!.,;:()\"'") for t in original]
    drop: set[int] = set()
    for i in range(len(plain)):
        for comparator in _PRICE_COMPARATORS:
            n = len(comparator)
            if (
                    tuple(plain[i : i + n]) == comparator
                    and i + n < len(plain)
                    and _NUMBER_TOKEN.match(plain[i + n])
            ):
                drop.update(range(i, i + n + 1))
                if i + n + 1 < len(plain) and plain[i + n + 1] in _PRICE_UNITS:
                    drop.add(i + n + 1)
    for i, token in enumerate(plain):
        if (
                _NUMBER_TOKEN.match(token)
                or _is_filler(plain, i)
                or (token in _PRICE_UNITS and i - 1 in drop)
        ):
            drop.add(i)
    if plain[:2] == ["goi", "y"]:
        drop.update((0, 1))
        if plain[2:3] == ["mon"] and any(i not in drop for i in range(3, len(plain))):
            drop.add(2)
    kept = [o for i, o in enumerate(original) if i not in drop]
    return " ".join(kept).strip("?!.,; ") or question


def looks_like_followup(question: str) -> bool:
    q = strip_accents(question)
    tokens = q.split()
    if not tokens:
        return False
    return len(tokens) <= 4 or tokens[0] in _FOLLOWUP_START or has_phrase(q, _FOLLOWUP_WORDS)


_TEMPORAL_BEFORE_NAY = {
    "hom",
    "ngay",
    "nam",
    "tuan",
    "thang",
    "buoi",
}  # "hôm nay", "tuần này"... là thời gian, KHÔNG phải đại từ


def has_followup_cue(question: str) -> bool:
    """Dấu hiệu RÕ RÀNG của câu nối tiếp (bắt đầu bằng 'còn/vậy/thế...' hoặc có
    'đó/này/kia/ấy'). Chặt hơn
    `looks_like_followup` (không tính độ dài) vì bản không-LLM sẽ NỐI câu trước vào, nối nhầm
    sẽ làm lạc đề.
    Không dấu thì 'này' và 'nay' giống nhau, nên 'nay' chỉ tính khi KHÔNG đứng sau
    hôm/ngày/năm/tuần/tháng."""
    tokens = re.findall(r"\w+", strip_accents(question))
    if not tokens:
        return False
    if tokens[0] in _FOLLOWUP_START:
        return True
    for i, token in enumerate(tokens):
        if token in ("do", "kia", "ay"):
            return True
        if token == "nay" and (i == 0 or tokens[i - 1] not in _TEMPORAL_BEFORE_NAY):
            return True
    return False


_SELECTION_RE = re.compile(
    r"^(?:chon|lay|dat|xem|mua|them|so|mon|cai|muc|lua\s+chon)?\s*(?:mon|cai|so|thu)?\s*#?(\d{1,2})\s*[.!?]*$"
)
_SELECTION_DETAIL_RE = re.compile(
    r"^(?:mon|san pham)\s+(?:so\s+|thu\s+)?#?(\d{1,2})\s+"
    r"(?:co (?:nhung )?gi|gom (?:nhung )?gi|co (?:nhung )?thanh phan gi|"
    r"gia bao nhieu|bao nhieu tien|con hang khong|het hang chua)"
    r"(?:\s+(?:vay|nhi|a|ha|nhe))?\s*[.!?]*$"
)
_NUMBERED_ITEM_RE = re.compile(r"^\s*(\d{1,2})[.)]\s*(.+?)\s*$")
_DETAIL_FOLLOWUP = re.compile(
    r"(?:(?:vay|the|con) )?(?:(?:mon|san pham|phan|suat) (?:nay|do|ay|kia)|no)?\s*"
    r"(?:co )?(?:con (?:hang|ban)|het hang|gia (?:bao nhieu|sao)|bao nhieu tien)"
    r"(?: (?:khong|chua|vay|nhi|a|ha|ban|shop|nhe))*"
)


def _extract_numbered_items(history: list[HistoryTurn]) -> dict[int, str]:
    """Trích danh sách đánh số (1., 2., ...) từ câu trả lời gần nhất của trợ lý."""
    last_assistant = next((t.content for t in reversed(history) if t.role == "assistant"), "")
    if not last_assistant:
        return {}
    items: dict[int, str] = {}
    for line in last_assistant.splitlines():
        m = _NUMBERED_ITEM_RE.match(line)
        if not m:
            continue
        idx = int(m.group(1))
        raw = re.sub(r"[*`]", "", m.group(2))
        # Cắt phần giá/trạng thái phía sau dấu '-', '—', ':' hoặc "(giá ...", "(41.000đ)"
        name = re.split(r"\s+[—\-–]\s+|:|\(\s*(?:giá\b|\d)", raw, maxsplit=1, flags=re.I)[0]
        # LLM hay viết "Phở bò (phần lớn)" trong khi thực đơn ghi "Phở bò phần lớn"
        name = " ".join(re.sub(r"[()]", " ", name).split()).strip(" •")
        if name and idx not in items:
            items[idx] = name
    return items


_INDEX = r"(?:(?:mon|so|thu|cai|muc)\s*){0,2}#?\d{1,2}"
_TOTAL = re.compile(
    r"(?:(?:toi|minh|em|cho|hoi|giup|tinh|tong|tien|gia|mua|lay|chon|ca|gop|dat|va) )*"
    rf"(?P<items>{_INDEX}(?:\s*(?:va|voi|cong|,|\+|&)\s*{_INDEX}){{1,9}})"
    r"(?: (?:thi|het|tong|cong|gia|bao|nhieu|tien|may|bn|vay|nhi|a|la|tinh|giup|"
    r"minh|voi|em|toi|nhe|lai|co|du|khong|shop|ha|tat|ca|dong))*"
)


def total_indices(question: str, history: list[HistoryTurn]) -> list[int]:
    plain = " ".join(strip_accents(question).strip(" .!?").split())
    match = _TOTAL.fullmatch(plain)
    if not match or not re.search(r"\b(?:mua|lay|mon|chon|dat|gia|tien|het|tong)\b", plain):
        return []
    if not history and not re.search(r"\b(?:mua|lay|mon|chon|dat)\b", plain):
        return []
    return [int(n) for n in re.findall(r"\d+", match["items"])]


def _resolve_selection(question: str, history: list[HistoryTurn]) -> str | None:
    """Chọn theo số hoặc phần tên duy nhất trong danh sách vừa đưa ra."""
    if not history:
        return None
    plain = strip_accents(question).strip(" .!?")
    items = _extract_numbered_items(history)
    if m := _SELECTION_RE.fullmatch(plain) or _SELECTION_DETAIL_RE.fullmatch(plain):
        return items.get(int(m.group(1)))
    if items and history[-1].content.startswith("Bạn muốn hỏi phiên bản nào?"):
        suffix = re.sub(r"^(?:(?:minh|toi) )?(?:chon|lay) ", "", plain)
        matches = [n for n in items.values() if (" " + strip_accents(n)).endswith(" " + suffix)]
        if len(matches) == 1:
            return matches[0]
    return None


class QueryProcessor:
    def __init__(self, llm=None):
        self.llm = llm  # LLMLike; None => không rewrite (chỉ chuẩn hóa + trích bộ lọc)

    async def process(self, question: str, history: list[HistoryTurn]) -> ProcessedQuery:
        original = normalize_spoken_prices(normalize_text(question))
        if budget := menu_budget(original):
            return ProcessedQuery(
                original, original, extract_filters(original), budget_dish=budget["dish"] or ""
            )
        plain = " ".join(re.findall(r"\w+", strip_accents(original)))
        if _MENU_LISTING.fullmatch(plain):
            return ProcessedQuery(original, original, menu_listing=True)
        if _DRINK_LIST.fullmatch(plain):
            return ProcessedQuery(
                original, original, extract_filters(original), budget_dish="do uong"
            )
        if match := _DISH_LIST_WITH_PRICE.fullmatch(plain):
            return ProcessedQuery(original, original, budget_dish=match["dish"])
        standalone, rewritten, carried_over = original, False, None
        selected = _resolve_selection(original, history)
        selection_requested = bool(
            _SELECTION_RE.fullmatch(strip_accents(original).strip(" .!?"))
            or _SELECTION_DETAIL_RE.fullmatch(strip_accents(original).strip(" .!?"))
        )
        if selection_requested and not selected:
            return ProcessedQuery(original, original, missing_selection=True)
        reference = None
        if selected:
            if _SELECTION_DETAIL_RE.fullmatch(strip_accents(original).strip(" .!?")):
                standalone = f"{selected}: {original}"
            else:
                standalone = f"{selected} có mô tả gì, giá bao nhiêu và còn hàng không?"
            rewritten = True
        elif history and _DETAIL_FOLLOWUP.fullmatch(plain):
            # Không cho LLM tự bổ sung tên phiên bản. Phân giải bằng dữ liệu sản phẩm thật.
            previous = next((t.content for t in reversed(history) if t.role == "user"), "")
            if previous:
                reference = previous[:300].strip()
                standalone, rewritten = f"{reference} {original}", True
                if self.llm is None:
                    carried_over = reference[:120]
        elif self.llm is not None and history and looks_like_followup(original):
            candidate = await self._rewrite(original, history)
            if candidate and candidate != original:
                standalone, rewritten = candidate, True
        elif (
                self.llm is None
                and history
                and has_followup_cue(original)
                and not has_phrase(strip_accents(original), GREETING + OFF_TOPIC)
        ):  # chào hỏi/lạc đề: không nối ngữ cảnh cũ
            # Không có LLM: dùng luật — nối câu hỏi gần nhất của khách vào đầu để truy
            # xuất/định tuyến có ngữ cảnh.
            previous = next((t.content for t in reversed(history) if t.role == "user"), "")
            if previous:
                standalone, rewritten = f"{previous[:300].rstrip()} {original}", True
                carried_over = previous[:120].strip()
        filters = extract_filters(standalone)
        for key, value in extract_filters(original).items():  # bộ lọc nói rõ ở câu gốc luôn thắng
            filters[key] = value
        return ProcessedQuery(
            original=original,
            standalone=standalone,
            filters=filters,
            rewritten=rewritten,
            carried_over=carried_over,
            selected_name=selected,
            product_reference=reference,
            missing_selection=selection_requested and not selected,
        )

    async def _rewrite(self, question: str, history: list[HistoryTurn]) -> str | None:
        lines = [
            f"{'Khách' if t.role == 'user' else 'Trợ lý'}: {t.content[:300]}" for t in history[-4:]
        ]
        messages = [
            {"role": "system", "content": _REWRITE_SYSTEM},
            {
                "role": "user",
                "content": "Lịch sử:\n"
                           + "\n".join(lines)
                           + f"\n\nCâu hỏi cuối của khách: {question}\nCâu hỏi độc lập:",
            },
        ]
        try:
            text, _ = await self.llm.generate(messages, max_tokens=80, temperature=0.0)
        except Exception:  # noqa: BLE001 - rewrite lỗi thì dùng câu gốc, không làm hỏng lượt chat
            log.warning("Rewrite lỗi, dùng câu gốc", exc_info=True)
            return None
        first = next((ln.strip().strip('"“”') for ln in text.splitlines() if ln.strip()), "")
        first = re.sub(r"^(câu hỏi (độc lập|viết lại)\s*:\s*)", "", first, flags=re.I)
        return first if first and len(first) <= 300 else None
