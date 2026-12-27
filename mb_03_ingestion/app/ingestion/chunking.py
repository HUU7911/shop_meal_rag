"""Chiến lược chunk THEO LOẠI dữ liệu (chốt ở đây, đo lại bằng eval):

FAQ     : 1 Q&A = 1 chunk, KHÔNG cắt. Text embed = câu hỏi + keywords (+ câu trả lời ngắn).
POLICY  : cắt theo heading (MarkdownHeaderTextSplitter), gắn đường dẫn heading vào đầu chunk
          Chia tiếp các đoạn dài, giữ phần chồng lặp khoảng 10%.
PRODUCT : Gộp tên, danh mục và mô tả. Không nhúng giá và trạng thái.
DOCUMENT: cắt theo heading/đoạn như POLICY.
"""

import re

from .payload import ChunkPayload, ContentType, content_hash, now_iso, point_id


def chunk_faq(item: dict) -> list[ChunkPayload]:
    """1 Q&A = 1 chunk, không cắt. Text embed = câu hỏi + keywords."""
    faq_id = str(item["id"])
    question = item["question"]
    answer = item["answer"]
    keywords = item.get("keywords") or []

    text = f"Câu hỏi: {question}\nTrả lời: {answer}"
    aliases = item.get("aliases") or []
    embed_text = " ".join([question, *keywords, *aliases]).strip()

    payload = ChunkPayload(
        chunk_id=point_id(ContentType.FAQ, faq_id, 0),
        document_id=faq_id,
        content_type="FAQ",
        title=question,
        text=text,
        chunk_index=0,
        content_hash=content_hash(text),
        updated_at=now_iso(),
        enabled=item.get("enabled", True),
        category=item.get("category"),
        faq_aliases=aliases or None,
        embed_text=embed_text,
    )
    return [payload]


def _split_long_text(text: str, *, max_words: int = 350, overlap_words: int = 35) -> list[str]:
    """Chia nhỏ đoạn văn quá dài theo đoạn/từ (~400-550 token) kèm ~10% overlap."""
    text = text.strip()
    if not text:
        return []
    words = text.split()
    if len(words) <= max_words:
        return [text]

    step = max(max_words - overlap_words, 1)
    parts: list[str] = []
    for start in range(0, len(words), step):
        part = " ".join(words[start : start + max_words]).strip()
        if part:
            parts.append(part)
        if start + max_words >= len(words):
            break
    return parts


def _chunk_markdown(
    markdown: str,
    meta: dict,
    *,
    content_type: ContentType,
    id_key: str,
    default_id: str,
    include_category: bool = False,
) -> list[ChunkPayload]:
    """Cắt markdown theo heading ## và gắn đường dẫn heading vào đầu mỗi chunk."""
    doc_id = str(meta.get(id_key, default_id))
    title = str(meta.get("title", doc_id))
    version = str(meta.get("version", "1.0"))
    effective_date = meta.get("effective_date") or None
    if effective_date and "T" not in str(effective_date):
        effective_date = f"{effective_date}T00:00:00Z"

    enabled = meta.get("enabled", True)
    if isinstance(enabled, str):
        enabled = enabled.lower() == "true"

    category = str(meta.get("category") or "").strip().upper() or None if include_category else None

    # Tách theo heading ##
    sections = [s.strip() for s in re.split(r"(?m)^##\s+", markdown) if s.strip()]
    chunks: list[ChunkPayload] = []

    # Bỏ qua phần đầu chỉ khi đó là tiêu đề # không có nội dung giới thiệu kèm theo
    if len(sections) > 1 and sections[0].startswith("#"):
        intro_heading, _, intro_body = sections[0].partition("\n")
        if intro_body.strip():
            subsections = [f"{intro_heading.lstrip('#').strip()}\n{intro_body}", *sections[1:]]
        else:
            subsections = sections[1:]
    else:
        subsections = sections

    chunk_idx = 0
    for sec in subsections:
        heading, _, content = sec.partition("\n")
        heading = heading.strip()
        content = content.strip()
        sub_parts = _split_long_text(content) if content else [""]

        for part in sub_parts:
            text = f"{title} > {heading}\n{part}".strip() if part else f"{title} > {heading}"
            payload = ChunkPayload(
                chunk_id=point_id(content_type, doc_id, chunk_idx),
                document_id=doc_id,
                content_type=content_type.value,
                title=title,
                text=text,
                chunk_index=chunk_idx,
                content_hash=content_hash(text),
                updated_at=now_iso(),
                enabled=enabled,
                category=category,
                version=version,
                effective_date=effective_date,
                embed_text=text,
            )
            chunks.append(payload)
            chunk_idx += 1

    return chunks


def chunk_policy(markdown: str, meta: dict) -> list[ChunkPayload]:
    """Cắt policy theo heading và gán đường dẫn heading vào đầu chunk."""
    return _chunk_markdown(
        markdown, meta, content_type=ContentType.POLICY, id_key="policy_id", default_id="policy"
    )


def chunk_document(markdown: str, meta: dict) -> list[ChunkPayload]:
    """Cắt document bổ sung theo heading/đoạn giống policy."""
    return _chunk_markdown(
        markdown,
        meta,
        content_type=ContentType.DOCUMENT,
        id_key="document_id",
        default_id="document",
        include_category=True,
    )


def chunk_product(product: dict) -> list[ChunkPayload]:
    """1 sản phẩm = 1 chunk: tên + danh mục + mô tả.
    QUY TẮC: Giá và trạng thái chỉ lưu snapshot để lọc thô, KHÔNG đưa vào text embed.
    """
    pid = str(product["product_id"])
    name = str(product["name"])
    category = str(product.get("category") or "")
    desc = str(product.get("description") or "")
    ptype = str(product.get("product_type") or "FOOD")

    # Text chỉ gồm tên, danh mục, mô tả (không chứa giá/status)
    text = f"{name} (Danh mục: {category}). {desc}".strip()

    price = float(product["price"]) if "price" in product and product["price"] is not None else None
    status = str(product.get("status") or "AVAILABLE")

    payload = ChunkPayload(
        chunk_id=point_id(ContentType.PRODUCT, pid, 0),
        document_id=pid,
        content_type="PRODUCT",
        title=name,
        text=text,
        chunk_index=0,
        content_hash=content_hash(text),
        updated_at=now_iso(),
        enabled=product.get("enabled", True),
        category=category,
        product_id=pid,
        product_type=ptype,
        status_snapshot=status,
        price_snapshot=price,
        source_url=product.get("url"),
        embed_text=text,
    )
    return [payload]
