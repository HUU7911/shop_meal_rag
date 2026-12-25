"""Generate a reproducible, group-disjoint Vietnamese intent dataset."""
import csv
import json
import random
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPLITS = ("train", "validation", "test")
SPEC = json.loads((HERE / "patterns.json").read_text("utf8"))
SEED = 3608


def fold(text):
    raw = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(ch for ch in raw if not unicodedata.combining(ch))


def key(text):
    return " ".join(re.findall("[a-z0-9]+", fold(text)))


def reserved():
    decoder = json.JSONDecoder()
    files = list((ROOT / "mb_02_embedding/eval").glob("golden*.jsonl"))
    files += [HERE.parent / "retrieval" / f"{split}.jsonl" for split in SPLITS]
    result = set()
    for file in files:
        for line in file.read_text("utf8").splitlines():
            while line.strip():
                line = line.strip()
                row, end = decoder.raw_decode(line)
                result.add(key(row["question"]))
                line = line[end:]
    return result


def options(items):
    return items.split("|")


def entities():
    menu = json.loads((ROOT / "data/products/food.json").read_text("utf8"))
    dishes = sorted({re.sub(" (ít cay|cay vừa|phần lớn|phần nhỏ)$", "", d["name"].lower())
                     for d in menu if d["status"] != "HIDDEN"})
    return dict(
        dish=dishes + options("món này|món đó|món vừa xem|suất này|món ở trên"),
        channel=options("web|app|ứng dụng di động|website Shop Meal|điện thoại|trang web của quán"),
        time=options("trưa mai|tối nay|ngày mai|thứ sáu|cuối tuần|sáng chủ nhật|trưa nay|tối thứ bảy"),
        meal=options("sáng|trưa|tối|khuya|xế chiều|trưa mai|sáng mai|tối nay|trưa nay"),
        n=[str(i) for i in range(2, 16)],
        p=[str(i)+unit for i in range(30, 105, 5) for unit in ("k", " nghìn", ".000 đồng")],
        pay=options("thẻ Visa|ví điện tử|thẻ ATM|MoMo|ZaloPay|thẻ tín dụng|chuyển khoản|thẻ ngân hàng"),
        area=options("Hà Nội|Đà Nẵng|Huế|quận 1|Cầu Giấy|Hải Phòng|Thủ Đức|Đà Lạt|Hội An|Nha Trang|Biên Hòa|Vũng Tàu|Bình Thạnh"),
        phase=options("quán đã nhận đơn|bếp đang làm|đơn đã xác nhận|tài xế đang tới|đã trả tiền|đã bấm đặt"),
        info=options("thông tin cá nhân|địa chỉ giao hàng|email|lịch sử chat|số điện thoại|dữ liệu tài khoản"),
        issue=options("giao thiếu món|shipper giao trễ|món bị đổ|quán gửi sai món|đồ ăn nguội|bếp quên ghi chú|hộp bị vỡ|món có mùi lạ"),
        food=options("đậu phộng|sữa|trứng|thịt bò|tôm|hành|ớt|tỏi|bơ|cua|cá|hải sản|đậu nành|bột mì|thịt heo"),
        taste=options("cay nhẹ|ít béo|không cay|thanh đạm|đậm vị|ít muối|chua ngọt|dễ ăn|giàu đạm|ít đường"),
        cat=options("món nước|món chay|đồ uống|trà sữa|món cơm|bún|phở|món tráng miệng|đồ ăn vặt|món khai vị|món gà|bánh mì|nước ép|món xào"),
        subject=options("toán cao cấp|hóa hữu cơ|sinh học|xác suất|thống kê|kinh tế|vật lý|lập trình|hình học|triết học|địa lý"),
        lang=options("Python|Java|JavaScript|Go|Rust|Ruby|PHP|Kotlin|Swift|TypeScript"),
        language=options("Anh|Trung|Pháp|Đức|Nga|Hàn|Nhật|Ý|Thái|Tây Ban Nha"),
        reason=options("xin nghỉ phép|xin việc|xin học bổng|xin chuyển lớp|xin nghỉ học|xin gia hạn|xin thực tập"),
        object=options("điện thoại|máy tính|loa bluetooth|đồng hồ|máy in|máy ảnh|xe đạp|tivi|máy lạnh|máy chiếu|máy giặt|bàn phím"),
        topic=options("mùa hè|tình yêu|bóng đá|vũ trụ|tuổi thơ|quê hương|tình bạn|trường học|biển cả|mặt trăng|âm nhạc"),
        order=options("đơn của mình|đơn tôi vừa đặt|đơn trưa nay của tôi|đơn gần nhất của mình|đơn vừa rồi|đơn hàng của em|đơn tối nay của anh|đơn mình đặt lúc nãy|đơn bên mình|đơn sáng nay của chị|đơn cơm của mình|đơn của tôi|đơn của tớ|đơn vừa chốt|đơn bên em|đơn khách vừa đặt|đơn mang về của mình"),
    )


PREFIX = options("shop ơi|bạn ơi|cho mình hỏi|cho em hỏi|anh ơi|chị ơi|ad ơi|quán ơi|bên mình ơi|ê bot|xin hỏi|chào shop|alo shop|bạn cho mình hỏi|mình hỏi chút|cho tớ hỏi|chào bạn|shop cho hỏi")
END = options("ạ|nhỉ|vậy ạ|nha|với ạ|nhé|được không|vậy|thế|với|ta|hả bạn|ạ shop|nhỉ bạn")
CALL = options("bạn|bot|shop|trợ lý|Shop Meal|em|anh|chị|bạn hiền|ad|cậu|bạn nhỏ|bồ|quán|trợ lý ảo|bạn chatbot|bạn thân|bạn bên shop|cả nhà|team Shop Meal")
SHORT = {"không": "ko", "mình": "mik", "được": "đc", "bao giờ": "baoh",
         "bao nhiêu": "bn", "vậy": "v", "rồi": "r", "chưa": "ch", "biết": "bít",
         "cảm ơn": "cám ơn", "bạn": "b", "giúp": "giùm", "gì": "j", "cho": "cho"}


def render(rng, pattern, slots, label, split):
    values = {k: rng.choice(slots[k]) for k in re.findall(r"{(\w+)}", pattern)}
    if "order" in values and rng.random() < .22:
        num = (SPLITS.index(split) + 1) * 10000 + rng.randrange(1000, 9999)
        values["order"] = rng.choice(["đơn #", "mã đơn ", "đơn hàng "]) + str(num)
    q = pattern.format(**values)
    roll = rng.random()
    if label == "SMALLTALK":
        who = rng.choice(CALL)
        if roll < .42:
            q = who + " ơi, " + q
        elif roll < .84:
            q += " " + who + " ơi"
        elif roll < .93:
            q = rng.choice(["ồ, ", "à, ", "ừ, ", "hihi, "]) + q
    else:
        if roll < .45:
            q = rng.choice(PREFIX) + ", " + q
        elif roll < .73 and not q.endswith(("chứ", "vậy", "sao", "với", "đi")):
            q += " " + rng.choice(END[:4])
    style = rng.random()
    if style < .2:
        q = fold(q)
    elif style < .35:
        for word in sorted(SHORT, key=len, reverse=True):
            if rng.random() < .65:
                q = re.sub(r"\b" + word + r"\b", SHORT[word], q)
    if rng.random() < .55:
        q = q[:1].upper() + q[1:]
    if label != "SMALLTALK" and rng.random() < .4:
        q += "?"
    return q


def original_rows():
    rng = random.Random(SEED)
    slots = entities()
    seen = reserved()
    rows = []
    for label, (size, patterns) in SPEC.items():
        patterns = list(patterns)
        rng.shuffle(patterns)
        cut = len(patterns) // 10
        parts = [patterns[2*cut:], patterns[:cut], patterns[cut:2*cut]]
        for split, part in zip(SPLITS, parts, strict=True):
            count = size * (8 if split == "train" else 1) // 10
            used = Counter()
            for attempt in range(count * 100):
                pattern = part[attempt % len(part)]
                q = render(rng, pattern, slots, label, split)
                k = key(q)
                # Limit variants that differ only by the order number.
                masked = re.sub(r"\b[123]\d{4}\b", "num", k)
                if k in seen or used[masked]:
                    continue
                used[masked] += 1
                seen.add(k)
                rows.append(dict(question=q, expected_intent=label, split=split,
                                 template=pattern, source="synthetic-v1"))
                count -= 1
                if count == 0:
                    break
            if count:
                raise ValueError((label, split, count))
    rng.shuffle(rows)
    for i, row in enumerate(rows, 1):
        row["id"] = f"intent-{i:05d}"
    return rows


def generate():
    rows = original_rows()
    extra = json.loads((HERE / "extra_patterns.json").read_text("utf8"))
    assert set(extra) == set(SPEC)
    rng = random.Random(SEED + 1)
    slots = entities()
    seen = reserved() | {key(r["question"]) for r in rows}
    masked = {re.sub(r"\b\d+\b", "num", x) for x in seen}
    added = []
    for label, (size, _) in SPEC.items():
        patterns = extra[label]
        rng.shuffle(patterns)
        cut = len(patterns) // 10
        parts = [patterns[2 * cut:], patterns[:cut], patterns[cut:2 * cut]]
        for split, part in zip(SPLITS, parts, strict=True):
            target = size * 2 * (8 if split == "train" else 1) // 10
            remaining = target
            for i in range(target * 150):
                template = part[i % len(part)]
                q = render(rng, template, slots, label, split)
                k = key(q)
                skeleton = re.sub(r"\b\d+\b", "num", k)
                if k in seen or skeleton in masked:
                    continue
                seen.add(k)
                masked.add(skeleton)
                added.append(dict(question=q, expected_intent=label, split=split,
                                  template=template, source="synthetic-v2"))
                remaining -= 1
                if not remaining:
                    break
            if remaining:
                raise ValueError((label, split, remaining))
    rng.shuffle(added)
    for i, row in enumerate(added, len(rows) + 1):
        row["id"] = f"intent-{i:05d}"
    return rows + added


def check(rows):
    assert len(rows) == len({r["id"] for r in rows}) == 30000
    keys = {key(r["question"]) for r in rows}
    assert len(keys) == len(rows) and not keys.intersection(reserved())
    owners = {}
    for r in rows:
        assert r["question"].strip() and r["expected_intent"] in SPEC
        assert owners.setdefault(r["template"], r["split"]) == r["split"]
    for split in SPLITS:
        counts = Counter(r["expected_intent"] for r in rows if r["split"] == split)
        assert counts == {label: 3 * n * (8 if split == "train" else 1) // 10
                          for label, (n, _) in SPEC.items()}
        print(split, counts)
    print(len(owners), "templates,", len(keys), "unique questions")


def main():
    rows = generate()
    check(rows)
    # Verify that the original dataset survives the extension before writing v2.
    for split in SPLITS:
        old_path = HERE / (split + ".jsonl")
        if old_path.exists():
            existing = [json.loads(line) for line in old_path.read_text("utf8").splitlines()]
            if existing and all(r["source"] == "synthetic-v1" for r in existing):
                original = [r for r in rows if r["split"] == split and r["source"] == "synthetic-v1"]
                if original != existing:
                    raise ValueError(f"Original records differ in {split}")
    verify = "--check" in sys.argv
    for split in SPLITS:
        path = HERE / (split + ".jsonl")
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows
                       if r["split"] == split)
        if verify:
            assert path.read_text("utf8") == data
        else:
            path.write_text(data, encoding="utf8")
    path = HERE / "intent.csv"
    fields = ["id", "question", "expected_intent", "split"]
    if not verify:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    with path.open(encoding="utf-8-sig", newline="") as f:
        assert list(csv.DictReader(f)) == [{k: r[k] for k in fields} for r in rows]


if __name__ == "__main__":
    main()
