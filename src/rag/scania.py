"""Local document search over the two approved SCANIA Version 2 PDFs."""
import hashlib
import json
from pathlib import Path

from .index import HybridLexicalIndex, tokenize
from .ingest import load_chunks, sha256_file
from .pipeline import answer_from_evidence

ROOT = Path(__file__).resolve().parents[2]
APPROVAL = ROOT / "configs/scania_rag_sources.json"
DEFAULT_INDEX = ROOT / "data/processed/rag/scania-v2/index"
STOP_WORDS = frozenset(
    "a an and are at by can could do does for from how i in is it me of on or please "
    "should that the their there this to tell use was were what when where which who why "
    "will with would you scania component dataset pdf research document".split()
)
REVIEWED_QUESTIONS = {
    "how is the last readout selected at random in validation": (
        2,
        "at random",
        "For each vehicle, a readout is selected at random as the last available observation. "
        "Earlier readouts are retained to simulate making a prediction with only the history available at that point.",
    ),
    "what are the class time windows before failure": (
        3,
        "48 to 24",
        "The challenge defines four event-proximity windows in anonymized units: class 1 covers 48 to 24, "
        "class 2 covers 24 to 12, class 3 covers 12 to 6, and class 4 covers 6 to 0 units before the event.",
    ),
}


def snippet(text, terms, maximum=260):
    words = text.split()
    positions = [i for i, word in enumerate(words) if terms.intersection(tokenize(word))]
    start = max(0, positions[0] - 8) if positions else 0
    # Cut at a word boundary and keep the exact extracted wording.
    output = " ".join(words[start:])
    excerpt = output if len(output) <= maximum else output[:maximum].rsplit(" ", 1)[0] + "…"
    return ("…" if start else "") + excerpt


class ScaniaDocuments:
    def __init__(self, index_dir=DEFAULT_INDEX, llm=None):
        if llm is not None and llm.is_local is not True:
            raise PermissionError("The SCANIA assistant accepts only a local LLM")
        self.llm = llm
        approval = json.loads(APPROVAL.read_text(encoding="utf-8"))
        chunks, manifest = load_chunks(index_dir)
        if manifest["source_manifest_sha256"] != sha256_file(APPROVAL):
            raise ValueError("SCANIA index does not match the approved source manifest")
        approved = {row["content_sha256"]: row for row in approval["documents"]}
        page_sets = {digest: set() for digest in approved}
        seen_ids = set()
        for row in chunks:
            digest = row["document_id"]
            source = approved.get(digest)
            page = row["page"]
            key = f"{digest}|{page}|{row['start_char']}|{row['end_char']}|{row['text']}"
            chunk_id = hashlib.sha256(key.encode()).hexdigest()
            if (source is None or type(page) is not int or not 1 <= page <= source["pages"]
                    or row["content_sha256"] != digest or row["chunk_id"] != chunk_id or chunk_id in seen_ids
                    or any(row[field] != source[field] for field in (
                        "source_reference", "title", "source_owner", "document_version",
                        "license", "rights_status", "rights_evidence", "confidentiality", "remote_processing_allowed",
                    ))):
                raise ValueError("Unverified SCANIA document chunk")
            seen_ids.add(chunk_id)
            page_sets[digest].add(page)
        if any(len(page_sets[digest]) != source["pages"] for digest, source in approved.items()):
            raise ValueError("SCANIA index has missing approved pages")
        self.index = HybridLexicalIndex(chunks)
        self.sources = approval["documents"]
        self.catalogue = approval["catalogue"]

    def status(self):
        return {
            "status": "DOCUMENT_ASSISTANT_AVAILABLE" if self.llm else "DOCUMENT_RETRIEVAL_AVAILABLE",
            "catalogue": self.catalogue,
            "document_count": len(self.sources),
            "page_count": sum(row["pages"] for row in self.sources),
            "documents": self.sources,
            "model": self.llm.model if self.llm else None,
        }

    def query(self, question, *, use_reviewed_answers=True):
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 600:
            raise ValueError("Enter a question of 1–600 characters")
        terms = {term for term in tokenize(question) if len(term) > 1} - STOP_WORDS
        minimum_matches = max(1, (len(terms) + 1) // 2)
        matches = [
            row for row in self.index.search(question, top_k=8)
            if len(terms.intersection(tokenize(row["text"]))) >= minimum_matches
        ][:5]
        if not matches:
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": "No relevant evidence was retrieved from the two approved PDFs.",
                    "citations": [], "evidence": []}
        evidence = [
            {field: row[field] for field in ("chunk_id", "title", "source_reference", "page", "license")}
            | {"snippet": snippet(row["text"], terms)}
            for row in matches
        ]
        reviewed = REVIEWED_QUESTIONS.get(" ".join(tokenize(question))) if use_reviewed_answers else None
        if reviewed:
            page, anchor, answer = reviewed
            for row, passage in zip(matches, evidence, strict=True):
                if (row["source_reference"].endswith("/2024_IDA_challenge_v2.pdf")
                        and row["page"] == page and anchor in " ".join(row["text"].lower().split())):
                    return {"status": "VERIFIED_REFERENCE_ANSWER", "answer": answer,
                            "citations": [passage], "evidence": evidence}
        if self.llm is None:
            return {"status": "EVIDENCE_ONLY", "answer": "Review the matching PDF passages below.",
                    "citations": [], "evidence": evidence}
        try:
            context = [row | {"text": snippet(row["text"], terms, maximum=850)} for row in matches[:3]]
            result = answer_from_evidence(question, context, self.llm, compact_ids=True)
        except RuntimeError:
            return {"status": "EVIDENCE_ONLY", "answer": "The local model could not finish. Review the retrieved passages.",
                    "citations": [], "evidence": evidence}
        except (ValueError, PermissionError):
            return {"status": "EVIDENCE_ONLY", "answer": "The reply failed citation verification. Review the retrieved passages.",
                    "citations": [], "evidence": evidence}
        return {"status": result["status"], "answer": result["answer"],
                "citations": result["citations"], "evidence": evidence}
