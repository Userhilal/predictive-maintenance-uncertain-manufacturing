"""Rights-gated local document ingestion with page-preserving OCR provenance."""
from __future__ import annotations

import hashlib
import io
import json
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from .chunking import chunk_page


SUPPORTED = {".pdf", ".txt", ".md", ".png", ".jpg", ".jpeg"}
MAX_DOCUMENT_BYTES = 50 * 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _ocr_image_bytes(data: bytes, *, language: str, coordinate_system: str = "IMAGE_PIXELS"):
    try:
        from PIL import Image
        import pytesseract
        from pytesseract import Output
    except ImportError as exc:
        raise RuntimeError(
            "OCR dependencies missing; install rag_env/requirements.txt in the RAG environment"
        ) from exc
    try:
        with Image.open(io.BytesIO(data)) as opened:
            if opened.width * opened.height > 50_000_000 or getattr(opened, "n_frames", 1) != 1:
                raise ValueError("Image exceeds pixel limit or is animated")
            image = opened.convert("RGB")
        result = pytesseract.image_to_data(
            image, lang=language, output_type=Output.DICT, config="--psm 3"
        )
    except Exception as exc:
        raise RuntimeError(
            "Image OCR failed. Verify that the Tesseract executable and requested language packs are installed."
        ) from exc

    grouped = {}
    for i, raw_text in enumerate(result.get("text", [])):
        text = str(raw_text).strip()
        try:
            confidence = float(result["conf"][i])
        except (ValueError, TypeError, KeyError):
            confidence = -1.0
        if not text or confidence < 0:
            continue
        key = (result.get("block_num", [0])[i], result.get("par_num", [0])[i])
        entry = grouped.setdefault(key, {
            "words": [], "confidences": [], "left": [], "top": [],
            "right": [], "bottom": [],
        })
        entry["words"].append(text)
        entry["confidences"].append(confidence)
        left = int(result["left"][i])
        top = int(result["top"][i])
        width = int(result["width"][i])
        height = int(result["height"][i])
        entry["left"].append(left)
        entry["top"].append(top)
        entry["right"].append(left + width)
        entry["bottom"].append(top + height)

    blocks = []
    for key, value in sorted(grouped.items()):
        text = " ".join(value["words"]).strip()
        if not text:
            continue
        blocks.append({
            "text": text,
            "region": {
                "x": min(value["left"]),
                "y": min(value["top"]),
                "width": max(value["right"]) - min(value["left"]),
                "height": max(value["bottom"]) - min(value["top"]),
                "coordinate_system": coordinate_system,
                "image_width": int(image.width),
                "image_height": int(image.height),
            },
            "ocr_confidence": sum(value["confidences"]) / len(value["confidences"]),
        })
    return blocks


def _extract_document(path: Path, *, ocr_language: str, min_native_chars: int):
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md"}:
        text = path.read_text(encoding="utf-8-sig")
        return [{
            "page": None, "text": text, "region": None,
            "extraction_method": "PLAIN_TEXT", "ocr_confidence": None,
        }]

    if suffix in {".png", ".jpg", ".jpeg"}:
        blocks = _ocr_image_bytes(path.read_bytes(), language=ocr_language)
        return [{
            "page": None,
            "text": block["text"],
            "region": block["region"],
            "extraction_method": "OCR_TESSERACT",
            "ocr_confidence": block["ocr_confidence"],
        } for block in blocks]

    if suffix == ".pdf":
        try:
            import pymupdf
        except ImportError as exc:
            raise RuntimeError(
                "PDF support requires PyMuPDF; install rag_env/requirements.txt"
            ) from exc
        pages = []
        with pymupdf.open(path) as pdf:
            for page_number, page in enumerate(pdf, start=1):
                text = unicodedata.normalize("NFC", page.get_text("text")).replace("\u00ad", "").strip()
                if len(text) >= min_native_chars:
                    pages.append({
                        "page": page_number, "text": text, "region": None,
                        "extraction_method": "PDF_TEXT", "ocr_confidence": None,
                    })
                    continue
                pixmap = page.get_pixmap(dpi=200, alpha=False)
                image_bytes = pixmap.tobytes("png")
                blocks = _ocr_image_bytes(
                    image_bytes,
                    language=ocr_language,
                    coordinate_system="PDF_RENDER_PIXELS_200DPI",
                )
                for block in blocks:
                    pages.append({
                        "page": page_number,
                        "text": block["text"],
                        "region": block["region"],
                        "extraction_method": "PDF_PAGE_OCR_TESSERACT",
                        "ocr_confidence": block["ocr_confidence"],
                    })
        return pages

    raise ValueError(f"Unsupported document extension: {suffix}")


def ingest_manifest(
    manifest_path: Path,
    corpus_root: Path,
    output_dir: Path,
    *,
    ocr_language: str = "eng",
    min_native_chars: int = 40,
    max_chunk_chars: int = 1200,
    chunk_overlap: int = 120,
):
    """Ingest only explicitly approved documents; never copies source documents."""
    manifest_path = Path(manifest_path).resolve(strict=True)
    corpus_root = Path(corpus_root).resolve(strict=True)
    output_dir = Path(output_dir).resolve()
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing RAG index: {output_dir}")
    manifest_bytes = manifest_path.read_bytes()
    source_manifest = json.loads(manifest_bytes.decode("utf-8"))
    if source_manifest.get("schema") != "rag-source-manifest-v1":
        raise ValueError("Unsupported source manifest schema")
    documents = source_manifest.get("documents")
    if not isinstance(documents, list) or not documents:
        raise ValueError("Source manifest must contain at least one document")

    chunks = []
    document_results = []
    seen_paths = set()
    seen_hashes = set()
    for record in documents:
        required = (
            "path", "title", "source_reference", "source_owner",
            "document_version", "license", "rights_evidence",
            "rights_status", "confidentiality",
        )
        if any(not isinstance(record.get(key), str) or not record[key].strip()
               for key in required):
            raise ValueError("Every document needs complete provenance and rights metadata")
        if record["rights_status"] != "APPROVED":
            raise PermissionError(f"Document rights are not approved: {record['path']}")
        if record["license"].strip().casefold() in {"unknown", "unverified", "none"}:
            raise PermissionError(f"Document license is not established: {record['path']}")
        if record["confidentiality"] not in {"PUBLIC", "INTERNAL", "CONFIDENTIAL"}:
            raise ValueError("Invalid confidentiality classification")
        remote_allowed = record.get("remote_processing_allowed", False)
        if type(remote_allowed) is not bool:
            raise ValueError("remote_processing_allowed must be boolean")
        if record["confidentiality"] != "PUBLIC" and remote_allowed is not False:
            raise PermissionError("Remote processing is disabled for internal/confidential documents")

        candidate = (corpus_root / record["path"]).resolve(strict=True)
        if not candidate.is_relative_to(corpus_root) or not candidate.is_file():
            raise PermissionError("Document path must resolve to a file inside the declared corpus root")
        relative = candidate.relative_to(corpus_root).as_posix()
        if relative in seen_paths:
            raise ValueError(f"Duplicate document path in manifest: {relative}")
        seen_paths.add(relative)
        if candidate.suffix.lower() not in SUPPORTED:
            raise ValueError(f"Unsupported document extension: {candidate.suffix}")
        size = candidate.stat().st_size
        if size <= 0 or size > MAX_DOCUMENT_BYTES:
            raise ValueError(f"Document size outside allowed range: {relative}")

        content_hash = sha256_file(candidate)
        if "content_sha256" in record and record["content_sha256"] != content_hash:
            raise ValueError(f"Source PDF SHA-256 mismatch: {relative}")
        if content_hash in seen_hashes:
            raise ValueError("Duplicate document bytes in source manifest")
        seen_hashes.add(content_hash)
        document_id = content_hash
        metadata = {
            "source_owner": record["source_owner"],
            "document_version": record["document_version"],
            "license": record["license"],
            "rights_evidence": record["rights_evidence"],
            "rights_status": "APPROVED",
            "confidentiality": record["confidentiality"],
            "remote_processing_allowed": remote_allowed,
            "content_sha256": content_hash,
        }
        extracted = _extract_document(
            candidate,
            ocr_language=ocr_language,
            min_native_chars=min_native_chars,
        )
        if "pages" in record and {page["page"] for page in extracted} != set(range(1, record["pages"] + 1)):
            raise ValueError(f"Some approved PDF pages have no extracted evidence: {relative}")
        document_chunks = []
        for page in extracted:
            document_chunks.extend(chunk_page(
                page["text"],
                document_id=document_id,
                page=page["page"],
                title=record["title"],
                source_reference=record["source_reference"],
                metadata=metadata,
                region=page["region"],
                extraction_method=page["extraction_method"],
                ocr_confidence=page["ocr_confidence"],
                max_chars=max_chunk_chars,
                overlap=chunk_overlap,
            ))
        chunks.extend(document_chunks)
        document_results.append({
            "document_id": document_id,
            "path": relative,
            "title": record["title"],
            "source_reference": record["source_reference"],
            "source_owner": record["source_owner"],
            "document_version": record["document_version"],
            "license": record["license"],
            "rights_evidence": record["rights_evidence"],
            "rights_status": "APPROVED",
            "confidentiality": record["confidentiality"],
            "remote_processing_allowed": remote_allowed,
            "content_sha256": content_hash,
            "bytes": size,
            "extracted_pages_or_blocks": len(extracted),
            "chunks": len(document_chunks),
            "extraction_methods": sorted({p["extraction_method"] for p in extracted}),
        })

    if not chunks:
        raise ValueError("No text evidence was extracted; no index was created")
    output_dir.mkdir(parents=True, exist_ok=False)
    chunks_path = output_dir / "chunks.jsonl"
    with chunks_path.open("x", encoding="utf-8", newline="\n") as stream:
        for chunk in chunks:
            stream.write(json.dumps(chunk, ensure_ascii=False, sort_keys=True) + "\n")

    ocr_methods_used = any(
        "OCR" in method
        for document in document_results
        for method in document["extraction_methods"]
    )
    ocr_engine_version = None
    if ocr_methods_used:
        import pytesseract
        ocr_engine_version = str(pytesseract.get_tesseract_version())
    index_manifest = {
        "schema": "rag-local-index-v1",
        "ocr_language": ocr_language if ocr_methods_used else None,
        "ocr_engine": "Tesseract" if ocr_methods_used else None,
        "ocr_engine_version": ocr_engine_version,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "document_count": len(document_results),
        "chunk_count": len(chunks),
        "documents": document_results,
        "chunks_file": "chunks.jsonl",
        "chunks_sha256": sha256_file(chunks_path),
        "source_documents_copied": False,
        "source_documents_modified": False,
        "remote_llm_enabled": False,
        "dense_semantic_embeddings_enabled": False,
        "visual_clip_indexing_enabled": False,
    }
    manifest_out = output_dir / "index_manifest.json"
    manifest_out.write_text(
        json.dumps(index_manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return index_manifest


def load_chunks(index_dir: Path) -> tuple[list[dict], dict]:
    index_dir = Path(index_dir)
    manifest_path = index_dir / "index_manifest.json"
    chunks_path = index_dir / "chunks.jsonl"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "rag-local-index-v1":
        raise ValueError("Unsupported RAG index schema")
    chunk_bytes = chunks_path.read_bytes()
    if hashlib.sha256(chunk_bytes).hexdigest() != manifest.get("chunks_sha256"):
        raise ValueError("RAG chunks SHA-256 mismatch")
    chunks = [
        json.loads(line)
        for line in chunk_bytes.decode("utf-8").splitlines()
        if line.strip()
    ]
    if len(chunks) != manifest.get("chunk_count"):
        raise ValueError("RAG index chunk count mismatch")
    return chunks, manifest
