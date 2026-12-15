"""Versioned evidence contracts shared by ingestion, retrieval and answer generation."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class EvidenceChunk:
    chunk_id: str
    document_id: str
    title: str
    source_reference: str
    source_owner: str
    document_version: str
    license: str
    rights_evidence: str
    confidentiality: str
    remote_processing_allowed: bool
    content_sha256: str
    page: int | None
    region: dict[str, Any] | None
    extraction_method: str
    ocr_confidence: float | None
    start_char: int
    end_char: int
    text: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_visual_evidence_contract(evidence: dict) -> None:
    """Fail closed unless the existing visual contract explicitly permits RAG use."""
    if evidence.get("schema") != "visual-evidence-v1":
        raise ValueError("Unsupported visual evidence schema")
    if evidence.get("rag_index_allowed") is not True:
        raise PermissionError("Visual evidence is not approved for RAG indexing")
    if evidence.get("transmission_allowed") is not True:
        raise PermissionError("Visual evidence is not approved for transmission")
    if evidence.get("rights") not in {"APPROVED", "LICENSED"}:
        raise PermissionError("Visual evidence rights are not cleared")
    provenance = evidence.get("provenance")
    if not isinstance(provenance, str) or not provenance.strip() or "unverified" in provenance.lower():
        raise PermissionError("Visual evidence provenance is not verified")
