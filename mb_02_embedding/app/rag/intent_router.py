"""Phân loại ý định bằng LUẬT trên văn bản đã bỏ dấu (khách hay gõ không dấu).

Thứ tự ưu tiên (dừng ở luật đầu tiên khớp):
 1. Có mã đơn                                            -> ORDER_STATUS
 2. Hỏi trạng thái đơn CỦA MÌNH (đơn + của tôi + đang ở đâu...) -> ORDER_STATUS
 3. Từ khóa chính sách/thanh toán/giao hàng/hủy đổi/đặt hàng -> FAQ_POLICY
 3b. Chủ đề không liên quan (thời tiết, bitcoin...) mà không nhắc món -> OUT_OF_SCOPE
 4. Nhắc món/giá/còn hàng hoặc có bộ lọc giá/danh mục      -> PRODUCT_DETAIL | PRODUCT_SEARCH
 5. Chào hỏi/cảm ơn ngắn                                  -> SMALLTALK
 6. Còn lại                                               -> FAQ_POLICY (retrieval + ngưỡng
 điểm quyết định có trả lời không)

Factory bật V3 cho các câu không có tín hiệu nghiệp vụ rõ ràng.
"""

import logging
import re
import unicodedata
from mb_01_api.app.schemas.chat_schema import Intent
from mb_02_embedding.app.rag.utils import extract_order_id, has_phrase, strip_accents

ORDER_WORDS = ["don", "don hang", "ma don"]
PERSONAL = [
    "cua toi",
    "cua minh",
    "toi da dat",
    "toi vua dat",
    "minh da dat",
    "minh vua dat",
    "don toi",
]
ORDER_STATUS_MARKERS = [
    "o dau",
    "dang o",
    "trang thai",
    "tinh trang",
    "da giao",
    "bao gio",
    "chua thay",
    "tra cuu",
    "kiem tra don",
    "theo doi",
    "giao toi dau",
    "toi dau roi",
    "giao chua",
    "bao lau nua",
    "den dau roi",
]

POLICY = [
    "dat mon",
    "dat hang",
    "mua hang",
    "bao hanh",
    "giam gia",
    "khuyen mai",
    "ma giam",
    "voucher",
    "uu dai",
    "coupon",
    "huy",
    "hoan tien",
    "doi tra",
    "chinh sach",
    "quy dinh",
    "dieu khoan",
    "bao mat",
    "phi ship",
    "ship tinh tien",
    "tinh tien ship",
    "phi giao",
    "phi van chuyen",
    "thoi gian giao",
    "giao hang bao lau",
    "thanh toan",
    "phuong thuc",
    "xuat hoa don",
    "ho tro",
    "lien he",
]

_MENU_NAVIGATION = re.compile(
    r"\b(?:xem|coi)\s+(?:menu|thuc don)(?:\s+(?:hom nay|bua nay|nay))?\s+(?:o dau|cho nao)\b"
)

PRODUCT_WORDS = [
    "mon",
    "mon an",
    "do an",
    "com",
    "bun",
    "pho",
    "thuc don",
    "menu",
    "do uong",
    "nuoc",
    "combo",
]
# "sản phẩm" quá chung ("quy trình bảo hành sản phẩm"): chỉ tính khi đi kèm từ hỏi giá/còn
# hàng/liệt kê.
WEAK_PRODUCT_WORDS = ["san pham"]
PRICE_WORDS = ["gia", "bao nhieu tien", "re", "re nhat", "re hon"]
STOCK_WORDS = ["con hang", "het hang", "con ban", "co ban khong"]
DETAIL_MARKERS = [
    "gia bao nhieu",
    "bao nhieu tien",
    "con hang",
    "het hang",
    "co chua",
    "khong chua",
    "thanh phan",
    "di ung",
    "dinh duong",
    "calo",
    "kcal",
    "con ban",
]
LISTING_MARKERS = [
    "san pham nao",
    "nhung mon nao",
    "co mon nao",
    "mon nao",
    "danh sach",
    "liet ke",
    "goi y",
    "nen an gi",
    "an gi",
    "menu",
    "thuc don",
    "re nhat",
    "duoi",
    "tren",
    "toi da",
    "toi thieu",
    "tu .{1,12} den",
]

GREETING = [
    "xin chao",
    "chao",
    "hello",
    "hi",
    "hey",
    "alo",
    "cam on",
    "thanks",
    "thank you",
    "tam biet",
    "bye",
    "hen gap lai",
]
SMALLTALK_PHRASES = [
    "ban la ai",
    "may la ai",
    "cau la ai",
    "bot la ai",
    "ban ten gi",
    "ten la gi",
    "ban lam duoc gi",
    "giup duoc gi",
    "ho tro duoc gi",
    "ho tro gi",
    "co the lam gi",
    "chuc nang gi",
    "tao la ai",
    "toi la ai",
    "minh la ai",
    "ban khoe khong",
    "khoe khong",
    "co ai o day khong",
    "nguoi that hay bot",
]
ACK_PHRASES = ["ok", "oke", "okie", "duoc roi", "tuyet voi", "hay qua", "gioi qua", "tot lam"]
SUGGEST_FOOD_PHRASES = [
    "an gi",
    "nen an gi",
    "doi qua",
    "co gi an",
    "an gi ngon",
    "mon gi ngon",
    "goi y mon",
]
OFF_TOPIC = [
    "thoi tiet",
    "bong da",
    "ty so",
    "chung khoan",
    "bitcoin",
    "lap trinh",
    "viet code",
    "python",
    "dich sang",
    "giai toan",
    "phuong trinh",
    "chinh tri",
    "bau cu",
    "xo so",
    "tu vi",
    "cuoc song",
    "viet email",
    "xin nghi phep",
    "lich hoc",
    "tieng anh",
    "lam tho",
    "ke chuyen",
    "xem phim",
    "choi game",
]

# Bỏ dấu thì "cháo" và "chào" giống nhau: nhận món cháo bằng chữ có dấu,
# câu gõ không dấu chỉ nhận khi đi kèm tên loại cháo.
_PORRIDGE = re.compile(r"(?<!\w)cháo(?!\w)")
_PORRIDGE_PLAIN = re.compile(r"(?<!\w)chao (?:ga|long|suon|vit|tom)(?!\w)")


def is_porridge(question: str) -> bool:
    text = unicodedata.normalize("NFC", question).lower()
    return bool(_PORRIDGE.search(text) or _PORRIDGE_PLAIN.search(text))


class IntentRouter:
    def __init__(self, enabled=False):
        self.model = None
        if enabled:
            try:
                from .intent_ml import Model
                model = Model()
                if set(model.labels) != {i.value for i in Intent}:
                    raise ValueError("Unexpected intent labels")
                self.model = model
                logging.getLogger(__name__).info("Intent V3 loaded")
            except Exception:
                logging.getLogger(__name__).warning("Intent V3 unavailable, using rules", exc_info=True)

    def route(self, question: str, filters: dict | None = None) -> Intent | None:
        rule = self._rules(question, filters)
        if self.model is None or rule is Intent.ORDER_STATUS:
            return rule
        q = strip_accents(question)
        product = rule in (Intent.PRODUCT_SEARCH, Intent.PRODUCT_DETAIL)
        # Đã có khoảng giá kèm từ chỉ món: tìm món luôn, không để mô hình hỏi lại.
        priced = any(k in (filters or {}) for k in ("max_price", "min_price"))
        if (
                product
                and priced
                and has_phrase(q, PRODUCT_WORDS + SUGGEST_FOOD_PHRASES)
                and not has_phrase(q, ["don", "ship"])
        ):
            return rule
        if _MENU_NAVIGATION.search(q) or has_phrase(q, [
                "gio mo cua", "mo cua luc", "gio dong cua", "xem don hang o dau",
                "cach xem don", "huong dan dat hang", "huy don", "phi ship",
                "ship tinh tien", "tinh tien ship", "dat mon online", "quy trinh bao hanh",
                "hinh thuc thanh toan", "phuong thuc thanh toan",
        ]):
            return Intent.FAQ_POLICY
        if rule is Intent.OUT_OF_SCOPE:
            return rule
        if rule is Intent.SMALLTALK and (len(q.split()) <= 3 or has_phrase(q, SMALLTALK_PHRASES)):
            return rule
        try:
            label, score = self.model.predict(question)
            # Mô hình dễ nhầm "cháo" thành lời chào.
            if product and is_porridge(question):
                if score < self.model.threshold or label == Intent.SMALLTALK.value:
                    return rule
            if score < .85 and rule in (Intent.PRODUCT_SEARCH, Intent.PRODUCT_DETAIL):
                if has_phrase(q, ["gia bao nhieu", "con hang", "goi y mon", "mon nao"]):
                    return rule
            if score < .85 and rule is Intent.FAQ_POLICY and has_phrase(q, POLICY):
                return rule
            if score < self.model.threshold or not any(c.isalnum() for c in question):
                return None
            return Intent(label)
        except Exception:
            logging.getLogger(__name__).warning("Intent V3 prediction failed, using rules")
            return rule

    def _rules(self, question: str, filters: dict | None = None) -> Intent:
        filters = filters or {}
        q = strip_accents(question)

        if filters.get("order_id") or extract_order_id(question):
            return Intent.ORDER_STATUS
        if (
            has_phrase(q, ORDER_WORDS)
            and has_phrase(q, PERSONAL)
            and has_phrase(q, ORDER_STATUS_MARKERS)
        ):
            return Intent.ORDER_STATUS
        if _MENU_NAVIGATION.search(q) or has_phrase(q, POLICY):
            return Intent.FAQ_POLICY

        # Chủ đề không liên quan đứng TRƯỚC nhánh sản phẩm: "giá bitcoin" chứa "giá" nhưng
        # không phải hỏi giá món.
        if has_phrase(q, OFF_TOPIC) and not has_phrase(q, PRODUCT_WORDS):
            return Intent.OUT_OF_SCOPE

        has_filters = any(k in filters for k in ("max_price", "min_price", "category"))
        weak_product = has_phrase(q, WEAK_PRODUCT_WORDS) and (
            has_phrase(q, DETAIL_MARKERS) or has_phrase(q, LISTING_MARKERS)
        )
        if (
            has_filters
            or weak_product
            or has_phrase(q, PRODUCT_WORDS)
            or has_phrase(q, PRICE_WORDS)
            or has_phrase(q, STOCK_WORDS)
            or has_phrase(q, SUGGEST_FOOD_PHRASES)
            or is_porridge(question)
        ):
            if (
                    has_phrase(q, DETAIL_MARKERS)
                    and not has_phrase(q, LISTING_MARKERS)
                    and not has_filters
            ):
                return Intent.PRODUCT_DETAIL
            return Intent.PRODUCT_SEARCH

        if (
            (has_phrase(q, GREETING) and len(q.split()) <= 6)
            or has_phrase(q, SMALLTALK_PHRASES)
            or (has_phrase(q, ACK_PHRASES) and len(q.split()) <= 4)
        ):
            return Intent.SMALLTALK
        return Intent.FAQ_POLICY
