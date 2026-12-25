"""Run from repository root with python -m training.retrieval.build."""
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from mb_03_ingestion.app.ingestion.chunking import chunk_faq, chunk_policy, chunk_product
from mb_03_ingestion.app.ingestion.cleaner import clean_record
from mb_03_ingestion.app.ingestion.loaders.policy_loader import PolicyLoader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "data"
SPLITS = ("train", "validation", "test")
PATTERNS = {
    "train": [
        "Cho mình xem thông tin {} nhé",
        "Quán bán {} giá bao nhiêu vậy?",
        "Mình muốn đọc mô tả {}",
        "Tra giúp mình {} còn hàng không?",
        "Menu ghi gì về {} vậy?",
        "shop oi check giup minh gia {}",
        "Mình đang tìm đúng món {} trên thực đơn",
        "Có thể xem chi tiết {} ở đâu?",
    ],
    "validation": [
        "Bên bạn tính bao nhiêu tiền cho {}?",
        "Tôi cần kiểm tra tình trạng bán của {}",
        "Gửi mình thông tin chi tiết về {} được chứ?",
        "tim tren menu giup toi {} voi",
    ],
    "test": [
        "Hôm nay quán còn bán {} chứ?",
        "Bạn giới thiệu sơ qua {} giúp mình đi",
        "Nếu gọi {} thì mình phải trả bao nhiêu?",
        "minh muon xem mo ta cua {}",
    ],
}
BROAD = {
    "train": ["Shop có những loại {} nào?", "Tìm tất cả phiên bản {} cho tôi"],
    "validation": ["Liệt kê các lựa chọn {} trên thực đơn"],
    "test": ["Mình chưa chọn cỡ, có mấy kiểu {} vậy?"],
}


def norm(s):
    s = unicodedata.normalize("NFD", s.casefold().replace("đ", "d"))
    return " ".join(re.findall("[a-z0-9]+", "".join(c for c in s if not unicodedata.combining(c))))


def reserve():
    # Old JSONL files can contain consecutive JSON objects on a single line.
    decoder = json.JSONDecoder()
    seen = set()
    for path in sorted((ROOT / "mb_02_embedding/eval").glob("golden*.jsonl")):
        for line in path.read_text(encoding="utf8").splitlines():
            line = line.strip()
            while line:
                item, end = decoder.raw_decode(line)
                seen.add(norm(item["question"]))
                line = line[end:].strip()
    return seen


def corpus():
    chunks = []
    families = defaultdict(list)
    for product in json.loads((DATA / "products/food.json").read_text(encoding="utf8")):
        if product["status"] == "HIDDEN" or not product.get("enabled", True):
            continue
        chunk = chunk_product(clean_record(product))[0]
        chunks.append(chunk)
        family = re.sub(r" (ít cay|cay vừa|phần lớn|phần nhỏ)$", "", chunk.title)
        families[family].append(chunk.chunk_id)
    for path in sorted((DATA / "faq").glob("*.json")):
        for faq in json.loads(path.read_text(encoding="utf8")):
            if faq.get("enabled", True):
                chunks.extend(chunk_faq(clean_record(faq)))
    for policy in PolicyLoader(DATA / "policies").load():
        if policy["enabled"]:
            row = clean_record(policy)
            chunks.extend(chunk_policy(row["content"], row))
    return {c.chunk_id: c for c in chunks}, families


def write(name, rows):
    (HERE / name).write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf8"
    )


def main():
    docs, families = corpus()
    reserved = reserve()
    seen = set()
    sets = {s: [] for s in SPLITS}
    owners = {}
    terms = {key: set(norm(c.title + " " + c.embed_text).split()) for key, c in docs.items()}

    def add(split, group, question, positives, intent):
        key = norm(question)
        if key in reserved or key in seen:
            return
        seen.add(key)
        for pid in positives:
            if owners.setdefault(docs[pid].document_id, split) != split:
                raise ValueError(group)
        sets[split].append(dict(
            id=f"{split}-{len(sets[split])+1:04d}", group=group, question=question,
            expected_intent=intent, expected_doc_ids=[docs[p].document_id for p in positives],
            expected_chunk_ids=positives, history=[], source="synthetic-v1",
        ))

    for i, family in enumerate(sorted(families)):
        split = SPLITS[(i % 10) // 8 + int(i % 10 == 9)]
        for cid in families[family]:
            for pattern in PATTERNS[split]:
                name = docs[cid].title.lower()
                text = pattern.format(name if not pattern.isascii() else norm(name))
                add(split, family, text, [cid], "PRODUCT_DETAIL")
        for pattern in BROAD[split]:
            add(split, family, pattern.format(family.lower()), families[family], "PRODUCT_SEARCH")

    lookup = {(c.document_id, c.chunk_index): k for k, c in docs.items()}
    faq_idx = 0
    for line in (HERE / "prompts.txt").read_text(encoding="utf8").splitlines():
        if not line.strip():
            continue
        ref, *questions = line.split("|")
        doc, _, section = ref.partition("/")
        cid = lookup[doc, int(section or 0)]
        if section:
            split = {"delivery": "test", "privacy": "validation", "cancellation": "train"}[doc]
            if f"> {section}." not in docs[cid].text:
                raise ValueError(ref)
        else:
            split = ("validation" if faq_idx % 6 == 1 else "test" if faq_idx % 6 == 4 else "train")
            faq_idx += 1
        for q in questions:
            add(split, doc, q, [cid], "FAQ_POLICY")

    triples = []
    for row in sets["train"]:
        positives = row["expected_chunk_ids"]
        q = set(norm(row["question"]).split())
        anchor = docs[positives[0]]
        candidates = [
            cid for cid, c in docs.items()
            if c.content_type == anchor.content_type and owners.get(c.document_id) == "train"
            and c.document_id not in row["expected_doc_ids"]
            and (c.content_type != "POLICY" or c.chunk_index > 0)
        ]
        if anchor.content_type == "POLICY":
            # Other training sections are distinct topics within the same policy.
            candidates = [cid for cid, c in docs.items() if c.document_id == anchor.document_id
                          and c.chunk_index > 0 and cid not in positives]
        if anchor.content_type == "FAQ":
            # Avoid ambiguous near-duplicates about order issues or support.
            prefix = anchor.document_id.rsplit("-", 1)[0]
            candidates = [k for k in candidates if not docs[k].document_id.startswith(prefix)]
        candidates.sort(key=lambda k: (-len(q & terms[k]) / len(q | terms[k]), k))
        for pid in positives:
            for neg in candidates[:2]:
                triples.append(dict(anchor=row["question"], positive=docs[pid].embed_text,
                                    negative=docs[neg].embed_text, query_id=row["id"],
                                    positive_chunk_id=pid, negative_chunk_id=neg))
    write("corpus.jsonl", [dict(chunk_id=k, document_id=d.document_id, title=d.title,
                                content_type=d.content_type, text=d.text, embed_text=d.embed_text)
                           for k, d in docs.items()])
    for split, rows in sets.items():
        write(split + ".jsonl", rows)
    write("triplets.jsonl", triples)
    print("corpus", Counter(c.content_type for c in docs.values()), "reserved", len(reserved))
    for split, rows in sets.items():
        print(split, len(rows), Counter(docs[r["expected_chunk_ids"][0]].content_type for r in rows))
    print("triplets", len(triples))


if __name__ == "__main__":
    main()
