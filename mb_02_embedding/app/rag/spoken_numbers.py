"""Đổi giá tiền đọc bằng chữ thành chữ số ("năm mươi nghìn" -> "50 nghìn").

Chỉ đổi khi ngữ cảnh chắc chắn là giá, để tên món ("cơm ba chỉ") được giữ nguyên.
Cùng quy tắc với chat-ui/src/lib/speechText.ts.
"""

import re

_DIGITS = {
    "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5,
    "nhăm": 5, "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9,
}
_WORDS = set(_DIGITS) | {"mười", "mươi", "chục", "trăm", "linh", "lẻ", "hăm"}
_UNITS = {"nghìn", "ngàn", "triệu"}
_COMPARATOR = re.compile(r"(?:^| )(?:dưới|trên|tối đa|tối thiểu|không quá|ít nhất)$")

_D = "(?:một|hai|ba|bốn|tư|năm|sáu|bảy|bẩy|tám|chín)"
_LAST = "(?:một|mốt|hai|ba|bốn|tư|năm|lăm|nhăm|sáu|bảy|bẩy|tám|chín)"
_TENS = f"(?:(?:{_D} (?:mươi|chục)|mười|hăm)(?: {_LAST})?|{_D} {_LAST})"
_UNDER_1000 = re.compile(f"(?:{_D} trăm(?: (?:(?:linh|lẻ) {_D}|{_TENS}))?|{_TENS}|{_D})")


def _parse(words: list[str]) -> int | None:
    if not _UNDER_1000.fullmatch(" ".join(words)):
        return None
    total, digit = 0, None
    for word in words:
        if word == "trăm":
            total, digit = total + (digit or 1) * 100, None
        elif word in ("mươi", "chục"):
            total, digit = total + (digit or 1) * 10, None
        elif word == "mười":
            total += 10
        elif word == "hăm":
            total += 20
        elif word not in ("linh", "lẻ"):
            if digit is not None:
                total += digit * 10  # "ba lăm" = 35
            digit = _DIGITS[word]
    return total + (digit or 0)


def normalize_spoken_prices(text: str) -> str:
    """Nhận văn bản đã chuẩn hóa NFC."""
    tokens = text.split()
    lower = [t.lower() for t in tokens]

    def at(i: int) -> str:
        return lower[i] if i < len(lower) else ""

    def unit(i: int) -> bool:
        return at(i).rstrip(".,?!") in _UNITS

    out: list[str] = []
    i = 0
    while i < len(tokens):
        end = i
        while at(end) in _WORDS:
            end += 1
        if end == i:
            out.append(tokens[i])
            i += 1
            continue
        run = lower[i:end]
        following = end + 1
        while at(following) in _WORDS or at(following).isdecimal():
            following += 1
        range_start = (
                i > 0 and lower[i - 1] == "từ" and at(end) in ("đến", "tới") and unit(following)
        )
        compared = _COMPARATOR.search(" ".join(lower[max(0, i - 2) : i])) and (
                "mươi" in run or "chục" in run
        )
        value = _parse(run)
        if value is not None and (unit(end) or range_start or compared):
            out.append(str(value))
        else:
            out.extend(tokens[i:end])
        i = end
    return " ".join(out)