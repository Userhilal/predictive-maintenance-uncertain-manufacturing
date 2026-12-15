"""Fail-closed bridge to the existing visual-evidence-v1 contract."""
from .contracts import validate_visual_evidence_contract


def admit_visual_evidence(evidence: dict) -> dict:
    """Return the evidence only when upstream rights and RAG permissions are explicit."""
    validate_visual_evidence_contract(evidence)
    return {
        "schema": "rag-visual-evidence-v1",
        "content_sha256": evidence["content_sha256"],
        "modality": "image",
        "provenance": evidence["provenance"],
        "rights": evidence["rights"],
        "rag_index_allowed": True,
        "transmission_allowed": True,
    }
