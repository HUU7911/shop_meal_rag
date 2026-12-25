"""Vietnamese intent preprocessing. No learned state or label-dependent rules."""
import re
import unicodedata

from mb_02_embedding.app.embedding.text_normalizer import normalize_text

SHORT = {
    "ko": "không", "khum": "không", "khg": "không", "mik": "mình",
    "đc": "được", "dc": "được", "baoh": "bao giờ", "bn": "bao nhiêu",
    "bít": "biết", "j": "gì", "r": "rồi", "v": "vậy", "ch": "chưa",
}
ABBR = re.compile(r"\b(?:" + "|".join(SHORT) + r")\b")
ORDER = re.compile(
    r"(?P<prefix>#\s*|\b(?:mã |ma )?(?:đơn|don)(?: hàng| hang)?\s+#?\s*)"
    r"\d{5,}\b(?![.,]\d|\s*(?:k|nghìn|nghin|đồng|dong|đ|vnd)\b)"
)


def preprocess(question: str) -> str:
    text = normalize_text(question).casefold()
    text = ORDER.sub(lambda m: m["prefix"].replace("#", " ").strip() + " order_id ", text)
    text = ABBR.sub(lambda m: SHORT[m[0]], text)
    return normalize_text(text)


def fingerprint(text: str) -> str:
    raw = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    raw = "".join(c for c in raw if not unicodedata.combining(c))
    return " ".join(re.findall("[a-z0-9_]+", raw))
