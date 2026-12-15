"""Deterministic page-preserving text chunking."""
from __future__ import annotations

import hashlib


def chunk_page(
    text: str,
    *,
    document_id: str,
    page: int | None,
    title: str,
    source_reference: str,
    metadata: dict,
    region: dict | None = None,
    extraction_method: str = "PDF_TEXT",
    ocr_confidence: float | None = None,
    max_chars: int = 1200,
    overlap: int = 120,
) -> list[dict]:
    if not isinstance(text, str) or not text.strip():
        return []
    if max_chars < 100 or overlap < 0 or overlap >= max_chars:
        raise ValueError("Invalid chunk size or overlap")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    chunks = []
    start = 0
    while start < len(normalized):
        end = min(start + max_chars, len(normalized))
        if end < len(normalized):
            boundary = max(
                normalized.rfind("\n", start + max_chars // 2, end),
                normalized.rfind(" ", start + max_chars // 2, end),
            )
            if boundary > start:
                end = boundary
        raw_start, raw_end = start, end
        body = normalized[raw_start:raw_end].strip()
        if body:
            raw = normalized[raw_start:raw_end]
            left_trim = len(raw) - len(raw.lstrip())
            right_trim = len(raw.rstrip())
            actual_start = raw_start + left_trim
            actual_end = raw_start + right_trim
            digest_input = (
                f"{document_id}|{page}|{actual_start}|{actual_end}|{body}"
            ).encode("utf-8")
            chunk_id = hashlib.sha256(digest_input).hexdigest()
            chunks.append({
                "chunk_id": chunk_id,
                "document_id": document_id,
                "title": title,
                "source_reference": source_reference,
                "page": page,
                "region": region,
                "extraction_method": extraction_method,
                "ocr_confidence": ocr_confidence,
                "start_char": actual_start,
                "end_char": actual_end,
                "text": body,
                **metadata,
            })
        if end >= len(normalized):
            break
        start = max(start + 1, end - overlap)
    return chunks
