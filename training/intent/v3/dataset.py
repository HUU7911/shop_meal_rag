"""Extend only train. Holdout data is used solely for duplicate exclusion."""
import json
import random
from collections import Counter
from pathlib import Path

from ..build import fold, reserved
from ..features import HERE
from ..preprocessing import fingerprint, preprocess

BASE = Path(__file__).parent
REPORT = HERE / "reports" / "v3"
MODEL = HERE / "models" / "v3.joblib"
SEED = 3610
SLOTS = {
    "vehicle": "xe đạp|xe hơi|ô tô|xe tải|xe máy|xe tay ga|xe điện|xe bán tải",
    "place": "Đà Nẵng|Hà Nội|Huế|Tây Ninh|Cần Thơ|Biên Hòa|quận 7|Đà Lạt|Vũng Tàu|Nha Trang|Long An|Hải Phòng|Thủ Đức|Bình Dương|Hà Đông|Quận 1",
    "money": "30k|45 nghìn|60k|85 ngàn|100k|120 nghìn|150k|200k|250 nghìn|300 ngàn|400k|500k|50 nghìn|70k",
    "item": "túi xách|tivi|đồng hồ|tai nghe|máy ảnh|máy tính|giày chạy|bàn phím|balo|xe đồ chơi|áo len|máy xay|đèn ngủ|ví da|điện thoại",
    "carrier": "bưu điện|chuyển phát nhanh|bưu cục|Viettel Post|đơn vị chuyển phát",
    "time": "6h|7h30|8 giờ|9h15|10 giờ|11 giờ|12h|1 giờ chiều|15h|4 giờ chiều|18h|7 giờ tối|20h30",
    "team": "Thái Lan|Việt Nam|Hàn Quốc|Nhật Bản|Arsenal|Liverpool|Chelsea|Real Madrid|Barcelona|Man City|Juventus|Bayern|Brazil|Argentina",
    "date": "hôm nay|tối mai|thứ ba|thứ tư|thứ năm|thứ sáu|cuối tuần|tuần sau|đầu tháng sau|chủ nhật|thứ hai",
    "league": "Champions League|ngoại hạng Anh|La Liga|Serie A|Bundesliga|V League|World Cup|Euro|Cúp FA|bóng đá quốc gia",
    "subject": "vật lý|hóa học|sinh học|tiếng Anh|tin học|văn|toán|địa lý|lịch sử|đại số|hình học",
    "grade": "3|4|5|6|7|8|9|10|11|12",
    "page": "12|18|21|25|30|37|42|53|75|81|90|100",
    "dish": "cơm gà|mì xào bò|gỏi cuốn|bánh mì trứng|cơm tấm|bún chả|bún cá|súp cua|bánh xèo|cơm sườn|phở bò|mì Ý|bún thịt nướng|cháo gà|cơm chiên|salad tôm|hủ tiếu|bò kho",
    "country": "Mỹ|Nhật|Hàn|Đức|Úc|Anh|Pháp|Canada|Thái Lan|Singapore",
    "order": "đơn mới nhất|phần ăn lúc nãy|đơn sáng nay|đơn hôm qua|suất cơm vừa đặt|đơn giao tới công ty|đơn hồi trưa|phần đặt hộ bạn|túi đồ ăn của em|đơn đặt trên web|đơn giao tận nhà|đơn vừa đặt|đơn ăn tối|đơn đặt qua app",
    "cat": "cơm|mì|bún|phở|bánh|cháo|đồ chay|đồ nướng|mì trộn|salad|súp|đồ ăn sáng|xôi|bánh mì|món cuốn",
    "food": "hành|tỏi|hải sản|thịt bò|đậu phộng|trứng|sữa|lạc|mè|tôm|ớt|đậu nành|thịt heo|tiêu|cá",
    "meal": "sáng|trưa|chiều|tối|khuya",
    "channel": "app|ứng dụng|điện thoại|trang web|web của quán|website|ứng dụng di động",
    "who": "shop|ad|bot|bạn|trợ lý|bạn ơi|anh|chị|quán|bạn hiền|trợ lý ảo|bạn nhỏ",
}
SLOTS = {k: v.split("|") for k, v in SLOTS.items()}
PREFIX = ["", "", "", "ủa ", "ad ơi ", "bạn ơi ", "cho hỏi ", "shop ơi ", "à ", "xin hỏi "]
SUFFIX = ["", "", "", " ạ", " nhỉ", " nha", " vậy", " với ạ", " ta", " ha"]


def read(path):
    return [json.loads(line) for line in path.read_text("utf8").splitlines()]


def extend():
    rng = random.Random(SEED)
    raw = {r["id"]: r for r in read(HERE / "train.jsonl")}
    train = read(HERE / "processed/train.jsonl")
    for r in train:
        r["template"] = raw[r["id"]]["template"]
        r["source"] = raw[r["id"]]["source"]
    seen = {fingerprint(preprocess(q)) for q in reserved()}
    templates = set()
    for split in ("train", "validation", "test", "challenge"):
        for row in read(HERE / (split + ".jsonl")):
            seen.add(fingerprint(preprocess(row["question"])))
            if "template" in row:
                templates.add(fingerprint(row["template"]))
    added = []
    for label, patterns in json.loads((BASE / "patterns.json").read_text("utf8")).items():
        for pattern in patterns:
            group = fingerprint(pattern)
            if group in templates:
                raise ValueError(pattern)
            templates.add(group)
            count = 0
            for _ in range(2000):
                slots = {k: rng.choice(v) for k, v in SLOTS.items()}
                slots["code"] = str(rng.randint(100, 9999))
                text = rng.choice(PREFIX) + pattern.format(**slots) + rng.choice(SUFFIX)
                if rng.random() < .22:
                    text = fold(text)
                if rng.random() < .18:
                    text = text.replace("không", "ko").replace("mình", "mik")
                text = preprocess(text)
                key = fingerprint(text)
                if key in seen:
                    continue
                seen.add(key)
                added.append(dict(id=f"v3-{len(added)+1:05}", question=text,
                                  expected_intent=label, template=pattern, source="synthetic-v3"))
                count += 1
                if count == 50:
                    break
            if count != 50:
                raise ValueError(pattern)
    print("Added", len(added), Counter(r["expected_intent"] for r in added), flush=True)
    seen.update(fingerprint(preprocess(r["question"])) for r in read(BASE / "fresh.jsonl"))
    for template in (
        "tôi mua {pair} thì hết bao nhiêu", "lấy món {pair} tổng bao nhiêu tiền",
        "tính tiền món số {pair} giúp mình", "chọn {pair} hết mấy tiền",
        "mua cả {pair} giá bao nhiêu", "tính tổng món {pair} với",
        "mình lấy {pair} hết bao nhiêu tiền", "gộp món {pair} lại bao nhiêu",
        "món {pair} tổng cộng bao nhiêu", "cho em hỏi mua {pair} có đủ tiền không",
    ):
        for i in range(1, 6):
            for j in range(1, 6):
                if i == j:
                    continue
                pair = f"{i} {rng.choice(['và', 'với', 'cộng', '+'])} {j}"
                q = preprocess(template.format(pair=pair))
                if rng.random() < .25:
                    q = fold(q)
                key = fingerprint(q)
                if key not in seen:
                    seen.add(key)
                    added.append(dict(id=f"total-{i}-{j}-{len(added)}", question=q,
                                      expected_intent="PRODUCT_DETAIL", template=template,
                                      source="menu-total"))
    print("Menu totals", sum(r["source"] == "menu-total" for r in added))
    path = BASE / "train.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in train+added), "utf8")
    return train + added


if __name__ == "__main__":
    extend()
