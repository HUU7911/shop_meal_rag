"""Detect food reactions separately from shopping intent. Never infer absence from menu text."""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

MODEL = Path(__file__).with_name("allergy_v1.json")


def normalize(text):
    text = text.lower().replace("đ", "d")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"\w+", text))


def score(q, model):
    words = q.split()
    features = set(words) | {a + " " + b for a, b in zip(words, words[1:])}
    return model["bias"] + sum(model["weights"].get(f, 0) for f in features)


@lru_cache(maxsize=1)
def _model():
    return json.loads(MODEL.read_text(encoding="utf8"))


_REACTION = re.compile(r"\b(?:di ?u(?:ng|g)|man cam|khong dung nap|kich ung|allergic|allergy)\b")
_NEGATED = re.compile(r"\b(?:khong|ko|k|chua) (?:he |bi |he bi |co )*(?:di ?ung|man cam|kich ung)\b")
_SYMPTOM = re.compile(r"\b(?:ngua|noi man|man do|me day|phat ban|sung moi|may day|kho tho|do da)\b")
_FOODS = {
    "gà": ("ga", "chicken"), "trứng": ("trung",), "đậu phộng": ("dau phong", "lac"),
    "sữa": ("sua", "milk"), "tôm": ("tom",), "cua": ("cua bien", "thit cua", "cua dong"),
    "hải sản": ("hai san",), "cá": ("ca",), "mực": ("muc",), "bò": ("bo",),
    "thịt heo": ("thit heo", "thit lon"), "mè": ("me", "vung"), "gluten": ("gluten",),
    "đậu nành": ("dau nanh", "dau tuong"), "lúa mì": ("lua mi", "bot mi"),
    "hạt điều": ("hat dieu",), "lactose": ("lactose",), "hạnh nhân": ("hanh nhan",),
}


def _declaration(q):
    if _NEGATED.search(q):
        return bool(_REACTION.search(_NEGATED.sub("", q)) or _SYMPTOM.search(q))
    if _REACTION.search(q):
        return True
    if not _SYMPTOM.search(q):
        return False
    return score(q, _model()) >= 0 or bool(re.search(r"\b(?:an|uong)\b", q) and _ingredients(q))


def _ingredients(q):
    # Use only the part describing a reaction, not dishes requested after it.
    match = _REACTION.search(q)
    if match:
        q = re.split(r"\b(?:goi y|thi|cho minh|cho toi|co mon|nen an|minh muon|an com|co the an)\b", q[match.end():])[0]
    q = re.sub(r"\b(?:ca phe|ca chua|ca rot|ca hai|bo qua|bo giup|bo mon|luc lac|me minh|me toi)\b", " ", q)
    q = re.sub(r"\btrung ga\b", "trung", q)
    q = re.sub(r"\bsua bo\b", "sua", q)
    found = [name for name, words in _FOODS.items() if any(
        re.search(r"\b" + w + r"\b", q) for w in words)]
    if re.search(r"(?:^\s*|\bvoi |\bva |\btom )cua(?:$| va | thi )", q) and "cua" not in found:
        found.append("cua")
    return found


def _short_reply(q):
    food = re.sub(r"^(?:va |them )| (?:nua|a|nhe)$", "", q)
    return food == "cua" or any(food in words for words in _FOODS.values())


def allergy_answer(question, history, contact, *, product_turn=False):
    """Return only controlled wording, including before the first streaming token."""
    q = normalize(question)
    direct = _declaration(q)
    previous = [normalize(t.content) for t in history if t.role == "user"]
    declarations = []
    for p in previous:
        if _declaration(p) or (declarations and _short_reply(p)):
            declarations.append(p)
    if re.search(r"\b(?:kho tho|sung luoi|sung hong|ngat xiu|sap ngat|soc phan ve)\b", q):
        return ("Nếu bạn đang khó thở, sưng lưỡi hoặc họng hay sắp ngất, hãy gọi cấp cứu ngay "
                "(115 ở Việt Nam) và nhờ người bên cạnh hỗ trợ. Đừng chờ cửa hàng phản hồi.")
    if not direct:
        if not declarations or _NEGATED.search(q):
            return None
        if not product_turn and not re.search(
            r"\b(?:mon khac|goi y|an gi|an duoc|mon nao|mon nay|mon do|mon thu|"
            r"con gi|doi mon|vay sao|cai nao|cai khac|thi sao|chon gi|chon mon)\b", q
        ) and not _short_reply(q):
            return None
    if direct or _short_reply(q):
        declarations.append(q)
    names = list(dict.fromkeys(n for p in declarations for n in _ingredients(p)))
    if not names:
        return ("Bạn cần tránh thành phần nào để mình lưu ý khi tư vấn? "
                "Mình chưa có bảng thành phần đầy đủ. Hãy nhờ cửa hàng kiểm tra cả nguy cơ "
                "nhiễm chéo trước khi đặt món.")
    avoid = ", ".join(names)
    message = f"Mình ghi nhận bạn cần tránh {avoid}. "
    if "gà" in names:
        if any(t.role == "assistant" and "com ga xoi mo" in normalize(t.content) for t in history):
            message += "Bạn nên bỏ qua cơm gà xối mỡ trong danh sách vừa rồi. "
        message += "Hãy kiểm tra cả nước dùng và bột nêm từ gà. "
    if not direct and not _short_reply(q):
        return (f"Vì bạn cần tránh {avoid}, mình chưa thể xác nhận món thay thế nào an toàn. "
                f"Bạn có thể nhờ {contact} chuyển câu này đến bếp trước khi đặt:\n\n"
                f"“Tôi cần tránh {avoid}. Bếp kiểm tra giúp nguyên liệu, nước dùng, gia vị và "
                "nguy cơ nhiễm chéo từ dầu chiên, dụng cụ dùng chung được không?”")
    return (message + "Mô tả món chưa đủ để xác nhận món nào an toàn. "
            f"Trước khi đặt, bạn hãy nhờ {contact} hỏi bếp về thành phần và nguy cơ nhiễm chéo "
            "khi dùng chung dầu chiên hoặc dụng cụ. Nếu bếp chưa xác nhận, bạn nên tránh món đó.")
