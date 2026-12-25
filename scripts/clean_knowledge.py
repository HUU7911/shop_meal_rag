"""Làm sạch detailed_ingredients_knowledge.json.

Chạy: python clean_knowledge.py <file_gốc.json> <food.json> <file_ra.json>
(cần build_dish_knowledge.py cùng thư mục)
Chỉ BỔ SUNG cảnh báo, không xóa. Giá và tình trạng không chép sang: lấy trực tiếp khi trả lời.
"""
import ast
import json
import sys
from pathlib import Path

from build_dish_knowledge import MEATS, VARIANT, build, find, rx

FROM_FILE = {"Hải sản/cá": "hải sản/cá", "Sữa": "sữa", "Trứng": "trứng",
             "Đậu nành": "đậu nành", "Lúa mì": "gluten/lúa mì"}
SEAFOOD = {"tôm", "cua", "mực/nhuyễn thể", "cá", "hải sản (chưa rõ loại)"}


def load(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))["products"]
    return ast.literal_eval(value) if isinstance(value, str) else value


def main():
    source, food_path, output = sys.argv[1:4]
    food = json.loads(Path(food_path).read_text(encoding="utf-8"))
    mine = {v["product_id"]: d for d in build(food) for v in d["bien_the"]}
    rows, added = [], {}
    for p in load(source):
        d = mine[p["product_id"]]
        raw = p["allergens_or_cross_contact_to_check"]
        old = {v for a in raw for k, v in FROM_FILE.items() if a.startswith(k)}
        if old & {"hải sản/cá"}:
            old.add("hải sản/cá")
        stated = set(d["di_ung_co_ghi"])
        check = set(d["di_ung_nghi_ngo"]) | old
        if (stated | check) & SEAFOOD:
            check.add("hải sản/cá")
        check -= stated
        for a in (stated | check) - old:
            if not (a in SEAFOOD and "hải sản/cá" in old):
                added.setdefault(a, set()).add(p["dish_key"])
        animal = bool(d["thit_co_ghi"] or (stated & SEAFOOD)
                      or rx("thịt|giò|chả lụa|ruốc").search(p["description"].lower()))
        drink = p["category"] in ("Đồ uống", "Tráng miệng")
        rows.append({
            "product_id": p["product_id"], "ten": p["name"],
            "mon_goc": VARIANT.sub("", p["name"]), "danh_muc": p["category"],
            "mo_ta_nguon": p["ingredient_summary_from_source"],
            "di_ung_co_ghi": sorted(stated), "di_ung_can_xac_nhan": sorted(check),
            "an_chay": "khong" if animal else "can_xac_nhan",
            "khau_phan": p["serving_size_label"],
            "che_bien": d["che_bien"], "thit": d["thit_co_ghi"],
            "do_cay": None if drink else p["recommendation_dimensions"]["spice_level"],
            "dinh_duong_uoc_tinh": p["nutrition_estimate_per_serving"],
            "dip_an": p["suggested_occasions"],
            "bep_xac_nhan": False,
        })
    Path(output).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(rows), "sản phẩm")
    for a, dishes in sorted(added.items()):
        print(f"+ {a}: {len(dishes)} món: {', '.join(sorted(dishes))}")
    print("không chay:", sum(r["an_chay"] == "khong" for r in rows))


if __name__ == "__main__":
    main()