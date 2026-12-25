"""Tạo bản nháp tri thức món ăn từ food.json.

Chạy: python build_dish_knowledge.py data/products/food.json [thư_mục_xuất]
- co_ghi: dấu hiệu có trong tên/mô tả món.
- nghi_ngo: suy đoán theo công thức thông thường, BẮT BUỘC bếp xác nhận.
- Danh sách trống KHÔNG có nghĩa là món không chứa chất đó.
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

VARIANT = re.compile(r"\s+(ít cay|cay vừa|không cay|cay nhiều|phần lớn|phần nhỏ|phần vừa)$", re.I)


def rx(words):
    return re.compile(rf"(?<!\w)(?:{words})(?!\w)")


# nhãn: (từ khóa ghi rõ, từ khóa để suy đoán)
ALLERGENS = {
    "tôm": ("tôm", "mắm đặc trưng"),
    "cua": ("cua", None),
    "mực/nhuyễn thể": ("mực", "hải sản"),
    "hải sản (chưa rõ loại)": ("hải sản", None),
    "cá": ("cá", "nước mắm|mắm"),
    "trứng": ("trứng", "chả trứng|sốt salad|há cảo|xíu mại"),
    "sữa": ("sữa|phô mai", "sốt salad|khúc bạch|pizza|bơ xay"),
    "đậu nành": ("đậu phụ|đậu hũ|đậu nành", "nước sốt|sốt bbq"),
    "gluten/lúa mì": (None, "bánh mì|mì ý|mì xào|pizza|hamburger|tẩm bột|há cảo|nem|chả giò"),
    "đậu phộng": ("đậu phộng|lạc", "gỏi cuốn|mì quảng|bún thịt nướng"),
    "hạt cây": ("hạnh nhân|hạt điều", None),
}
MEATS = {"bò": "bò", "heo": "heo|sườn|giò heo|chả lụa|pate|bì", "gà": "gà", "vịt": "vịt"}
METHODS = {"chiên/rán": "chiên|rán|rang|xối mỡ", "nướng": "nướng", "hấp": "hấp",
           "xào": "xào", "kho/rim": "kho|rim", "món nước": "nước dùng|nước lèo|canh|súp|cháo"}


def find(table, text):
    return [name for name, words in table.items() if rx(words).search(text)]


def build(products):
    dishes = {}
    for p in products:
        base = VARIANT.sub("", unicodedata.normalize("NFC", p["name"])).strip()
        variant = p["name"][len(base):].strip()
        desc = unicodedata.normalize("NFC", p["description"]).split("Phiên bản")[0].strip()
        d = dishes.get(base)
        if d is None:
            text = f"{base}. {desc}".lower()
            stated = [a for a, (s, _) in ALLERGENS.items() if s and rx(s).search(text)]
            guessed = [a for a, (_, g) in ALLERGENS.items()
                       if g and a not in stated and rx(g).search(text)]
            d = dishes[base] = {
                "ten_mon": base, "danh_muc": p["category"], "mo_ta": desc,
                "di_ung_co_ghi": stated, "di_ung_nghi_ngo": guessed,
                "thit_co_ghi": find(MEATS, text), "che_bien": find(METHODS, text),
                "xep_loai_chay": p["category"] == "Món chay",
                "bep_xac_nhan": False, "bien_the": [],
            }
        # Giá và tình trạng cố ý không chép: pipeline lấy trực tiếp từ nguồn sản phẩm.
        d["bien_the"].append({"product_id": p["product_id"], "phien_ban": variant})
    return list(dishes.values())


def main():
    src = Path(sys.argv[1])
    out = Path(sys.argv[2] if len(sys.argv) > 2 else ".")
    out.mkdir(parents=True, exist_ok=True)
    dishes = build(json.loads(src.read_text(encoding="utf-8")))
    (out / "dish_knowledge_draft.json").write_text(
        json.dumps(dishes, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out / "phieu_bep_xac_nhan.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ten_mon", "mo_ta", "di_ung_co_ghi", "di_ung_nghi_ngo",
                    "nguyen_lieu_day_du", "gia_vi_nuoc_dung_sot", "nguy_co_nhiem_cheo",
                    "nguoi_xac_nhan", "ngay_xac_nhan"])
        for d in dishes:
            w.writerow([d["ten_mon"], d["mo_ta"], "; ".join(d["di_ung_co_ghi"]),
                        "; ".join(d["di_ung_nghi_ngo"]), "", "", "", "", ""])
    assert sum(len(d["bien_the"]) for d in dishes) == len(dishes and json.loads(src.read_text("utf-8")))
    print(len(dishes), "món gốc")


if __name__ == "__main__":
    main()