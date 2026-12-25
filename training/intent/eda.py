"""Run python -m training.intent.eda at repository root."""
import csv
import json
import re
from collections import Counter, defaultdict
from html import escape
from statistics import mean, median

from rapidfuzz import fuzz, process

from .build import HERE, SPEC, SPLITS, reserved
from .preprocessing import ABBR, fingerprint, preprocess

REPORT = HERE / "reports"
OUT = HERE / "processed"
PRIORITY = ("test", "validation", "train")
CUES = {
    "Nghi vấn phạm vi": r"^đơn mua .*trên sàn khác|^tra đơn sửa|^dịch tên món",
    "Giao thoa chính sách và món": r"^có chương trình combo|^giá trên menu|^giá của .*đã tính|^.*có được đóng hộp riêng",
    "Giao thoa trạng thái và yêu cầu": r"giao trước giờ hẹn|^check giúp trạng thái thanh toán|^.*có bị giao nhầm",
    "Cần ngữ cảnh": r"\b(mon nay|mon do|mon vua xem|suat nay|mon o tren)\b",
    "Kết hợp bất thường": r"\b(nuoc ep|tra sua|tra dao|ca phe|sinh to)\b.*\b(cay|nuoc cham|dau mo|muoi|nuoc sot)\b",
}


def write_csv(name, fields, items):
    with (REPORT / name).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(items)


def read_data():
    rows, ids, templates = [], set(), {}
    for split in SPLITS:
        path = HERE / f"{split}.jsonl"
        for line in path.read_text("utf8").splitlines():
            r = json.loads(line)
            q = r["question"]
            if (r["id"] in ids or r["split"] != split or r["expected_intent"] not in SPEC
                    or not q.strip() or "�" in q or re.search(r"[{}]", q)):
                raise ValueError(r["id"])
            if templates.setdefault(r["template"], split) != split:
                raise ValueError(r["template"])
            ids.add(r["id"])
            r["text"] = preprocess(q)
            r["key"] = fingerprint(r["text"])
            if not r["key"] or preprocess(r["text"]) != r["text"]:
                raise ValueError(q)
            rows.append(r)
    with (HERE / "intent.csv").open(encoding="utf-8-sig", newline="") as file:
        raw = list(csv.DictReader(file))
    if sorted(raw, key=lambda r: r["id"]) != sorted(
        [{k: r[k] for k in ("id", "question", "expected_intent", "split")} for r in rows],
        key=lambda r: r["id"],
    ):
        raise ValueError("CSV differs from JSONL")
    return rows


def separate(rows, external):
    buckets = defaultdict(list)
    for r in rows:
        buckets[r["key"]].append(r)
    keep, excluded = [], []
    for key, group in buckets.items():
        group.sort(key=lambda r: (PRIORITY.index(r["split"]), r["id"]))
        conflict = len({r["expected_intent"] for r in group}) > 1
        for i, r in enumerate(group):
            if conflict:
                reason = "label_conflict"
            elif key in external:
                reason = "external_overlap"
            elif i:
                reason = "duplicate"
            else:
                keep.append(r)
                continue
            excluded.append(dict(r, reason=reason, reference=group[0]["id"] if i else ""))
    return keep, excluded


def similar(rows):
    # Compare each held-out query with the closest training question by normalized Indel ratio.
    train = [r for r in rows if r["split"] == "train"]
    choices = [r["key"] for r in train]
    for r in rows:
        if r["split"] == "train":
            continue
        hit = process.extractOne(r["key"], choices, scorer=fuzz.ratio, score_cutoff=90)
        if hit:
            _, score, idx = hit
            t = train[idx]
            yield dict(r, score=round(score, 3), train_id=t["id"], train_text=t["question"],
                       train_label=t["expected_intent"], mismatch=t["expected_intent"] != r["expected_intent"])


def stats(rows):
    sizes = sorted(len(r["text"].split()) for r in rows)
    return dict(n=len(rows), mean=round(mean(sizes), 2), median=median(sizes),
                p95=sizes[(95*len(rows)-1)//100], min=sizes[0], max=sizes[-1],
                chars_mean=round(mean(len(r["text"]) for r in rows), 2),
                unaccented=sum(r["question"].isascii() for r in rows),
                shorthand=sum(bool(ABBR.search(r["question"].casefold())) for r in rows),
                masked=sum("order_id" in r["text"] for r in rows))


def keywords(rows):
    stop = set("ơi bạn shop mình em cho hỏi với anh chị có không gì là ạ của nào tôi được giúp ở quán thì và hay cần muốn để khi này vào bên ad nha nhỉ vậy".split())
    stop |= {fingerprint(w) for w in stop}
    for label in SPEC:
        counts = Counter()
        for r in rows:
            if r["expected_intent"] == label and r["split"] == "train":
                counts.update(sorted(set(re.findall(r"\b[^\W\d]+\b", r["text"])) - stop))
        for word, n in counts.most_common(12):
            yield dict(label=label, word=word, documents=n)


def dashboard(m, terms):
    a = m["raw"]
    html = """<!doctype html><html lang="vi"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Shop Meal · Chất lượng dữ liệu</title>
    <style>body{font:16px/1.55 system-ui;color:#152f40;background:#f1f5f5;margin:auto;
    max-width:1080px;padding:4vw}section{background:white;border-radius:14px;padding:22px;
    margin:18px 0;overflow:auto}h1,h2{line-height:1.22;margin:8px 0 16px}
    small,a{color:#006c65}table{border-collapse:collapse;width:100%}td,th{padding:9px;
    border-bottom:1px solid #dfebea;text-align:left}b{color:#006c65}
    i{display:block;height:12px;background:#12847d;border-radius:3px}
    .chart{display:grid;grid-template-columns:150px 1fr 66px;align-items:center;
    gap:10px;font-size:14px}a{margin-right:16px}</style>
    <small>SHOP MEAL / INTENT CLASSIFICATION</small><h1>Chất lượng dữ liệu tiếng Việt</h1>"""
    html += f"""<section><b>{a['n']:,} câu gốc · {m['templates']} mẫu · {m['kept']:,} câu sau lọc</b>
    <p>Đã tách {a['n']-m['kept']} dòng. Có {m['cross_split_groups']} nhóm trùng giữa các tập
    và {m['conflicts']} nhóm khác nhãn sau chuẩn hóa. Các nhóm này có thể giao nhau.</p>
    <p>Trong dữ liệu gốc, {a['unaccented']} câu chỉ dùng ASCII, {a['shorthand']} câu có từ viết tắt
    thuộc từ điển và {a['masked']} câu được thay mã đơn bằng order_id.</p></section>
    <section><h2>Phân bố sau lọc</h2><div class="chart">"""
    mx = max(x["n"] for x in m["labels"].values())
    for label, s in m["labels"].items():
        html += f'<span>{label}</span><i style="width:{100*s["n"]/mx}%"></i><b>{s["n"]}</b>'
    html += """</div><table><tr><th>Nhãn</th><th>Train</th><th>Validation</th>
    <th>Test</th><th>Trung vị</th><th>P95</th><th>Từ phổ biến trong train</th></tr>"""
    for label, s in m["labels"].items():
        words = ", ".join(escape(t["word"]) for t in terms if t["label"] == label)
        html += f"<tr><td>{label}</td>" + "".join(f"<td>{s[k]}</td>" for k in (*SPLITS,"median","p95"))
        html += f"<td>{words}</td></tr>"
    html += """</table><p>Độ dài tính theo đơn vị cách nhau bằng khoảng trắng. P95 là mốc bao phủ
    ít nhất 95% câu. Từ phổ biến tính theo số câu chứa từ sau khi bỏ một số từ đệm.</p></section>
    <section><h2>Độ dài câu sau lọc</h2><div class="chart">"""
    for interval, count in m["histogram"].items():
        html += f'<span>{interval}</span><i style="width:{100*count/max(m["histogram"].values())}%"></i><b>{count}</b>'
    html += f"""</div></section><section><h2>Câu cần xem lại</h2>
    <p>{m['near']['validation']} câu validation và {m['near']['test']} câu test có câu train gần nhất
    đạt ít nhất 90/100 theo RapidFuzz ratio trên văn bản bỏ dấu. Trong đó {m['different_label']}
    cặp khác nhãn. Giữ các câu này để rà soát vì độ giống ký tự không xác định được ý định.</p>
    <p>{m['review']} câu được gắn cờ theo quy tắc về ngữ cảnh, phạm vi hoặc cách kết hợp từ.
    Cờ là gợi ý kiểm tra, không phải kết luận sai nhãn. Toàn bộ dữ liệu được sinh theo mẫu,
    nên cần kiểm thử thêm trên hội thoại độc lập.</p>
    <a href="excluded.csv">Dòng đã tách</a><a href="near.csv">Cặp gần trùng</a>
    <a href="review.csv">Câu cần duyệt</a><a href="quality.json">Số liệu</a></section></html>"""
    (REPORT / "index.html").write_text(html, encoding="utf8")


def main():
    rows = read_data()
    external = {fingerprint(preprocess(q)) for q in reserved()}
    keep, excluded = separate(rows, external)
    groups = defaultdict(list)
    for r in rows:
        groups[r["key"]].append(r)
    near = sorted(similar(keep), key=lambda r: (-r["mismatch"], -r["score"]))
    review = []
    for r in keep:
        flags = [name for name, regex in CUES.items()
                 if re.search(regex, r["template"]) or re.search(regex, r["key"])]
        if flags:
            review.append(dict(r, flags=" | ".join(flags)))
    terms = list(keywords(keep))
    m = dict(raw=stats(rows), kept=len(keep), templates=len({r["template"] for r in rows}),
             excluded=Counter(r["reason"] for r in excluded),
             raw_unique=len({fingerprint(r["question"]) for r in rows}),
             normalized_unique=len(groups),
             cross_split_groups=sum(len({r["split"] for r in g}) > 1 for g in groups.values()),
             conflicts=sum(len({r["expected_intent"] for r in g}) > 1 for g in groups.values()),
             near={s: sum(r["split"] == s for r in near) for s in SPLITS[1:]},
             different_label=sum(r["mismatch"] for r in near), review=len(review),
             splits=Counter(r["split"] for r in keep), labels={}, histogram={})
    for label in SPEC:
        sub = [r for r in keep if r["expected_intent"] == label]
        m["labels"][label] = stats(sub) | Counter(r["split"] for r in sub)
    for low, high in [(1,5),(6,10),(11,15),(16,20),(21,10000)]:
        name = f"{low}–{high}" if low < 21 else "21+"
        m["histogram"][name] = sum(low <= len(r["text"].split()) <= high for r in keep)
    OUT.mkdir(exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    for split in SPLITS:
        with (OUT / f"{split}.jsonl").open("w", encoding="utf8") as file:
            for r in keep:
                if r["split"] == split:
                    obj = dict(id=r["id"], question=r["text"], expected_intent=r["expected_intent"])
                    print(json.dumps(obj, ensure_ascii=False), file=file)
    fields = ["id","split","expected_intent","question","text"]
    write_csv("excluded.csv", ["reason","reference"] + fields, excluded)
    write_csv("near.csv", ["score","mismatch"] + fields + ["train_id","train_label","train_text"], near)
    write_csv("review.csv", ["flags"] + fields, review)
    write_csv("keywords.csv", ["label","word","documents"], terms)
    (REPORT / "quality.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), "utf8")
    dashboard(m, terms)
    print(json.dumps(m, ensure_ascii=False, indent=2))
    for r in near[:4]:
        print(r["score"], r["question"], " / ", r["train_text"])


if __name__ == "__main__":
    main()
