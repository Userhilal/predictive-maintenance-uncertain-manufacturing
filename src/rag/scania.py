"""Local document search over the two approved SCANIA Version 2 PDFs."""
import hashlib
import json
from itertools import zip_longest
from pathlib import Path

from .index import HybridLexicalIndex, tokenize
from .ingest import load_chunks, sha256_file
from .grounded_groq import english_query, grounded_answer
from .scania_query import OFF_SCOPE, normalize, retrieval_query

ROOT = Path(__file__).resolve().parents[2]
APPROVAL = ROOT / "configs/scania_rag_sources.json"
DEFAULT_INDEX = ROOT / "data/processed/rag/scania-v2/index-groq-v1"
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


def snippet(text, terms, maximum=260, split=tokenize):
    words = text.split()
    positions = [i for i, word in enumerate(words) if terms.intersection(split(word))]
    start = max(0, positions[0] - 8) if positions else 0
    # Cut at a word boundary and keep the exact extracted wording.
    output = " ".join(words[start:])
    excerpt = output if len(output) <= maximum else output[:maximum].rsplit(" ", 1)[0] + "…"
    return ("…" if start else "") + excerpt


class ScaniaDocuments:
    def __init__(self, index_dir=DEFAULT_INDEX, llm=None, *, allow_cloud=False, hybrid=False):
        if llm is not None and not (allow_cloud and getattr(llm, "provider", None) == "Groq"):
            raise PermissionError("Groq document generation requires explicit permission to send public excerpts.")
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
        self.retrieval = {"method": "BM25_TFIDF_RRF"}
        if hybrid:
            from .latent import LatentHybridIndex, VERSION
            self.index = LatentHybridIndex(self.index)
            self.retrieval = {"method": VERSION, "dimensions": self.index.dimensions,
                              "index_fingerprint": self.index.fingerprint}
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
            "provider": "Groq" if self.llm else None,
            "retrieval": self.retrieval,
        }

    def query(self, question, *, use_reviewed_answers=True, document=None, page=None, use_cloud=True):
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 600:
            raise ValueError("Enter a question of 1–600 characters")
        search, french = retrieval_query(question)
        refusal = ("Les documents approuvés n’apportent pas de réponse à cette question." if french
                   else "No relevant evidence was retrieved from the two approved PDFs.")
        if OFF_SCOPE.search(normalize(question)):
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": refusal, "citations": [], "evidence": []}
        if document is not None and (not isinstance(document, str) or document not in {row["path"] for row in self.sources}):
            raise ValueError("Choose an approved SCANIA PDF.")
        if page is not None and (type(page) is not int or not 1 <= page <= 10):
            raise ValueError("Choose a physical PDF page from 1 to 10.")
        translated = None
        if french and self.llm is not None and use_cloud:
            try:
                translated = english_query(question, self.llm)
            except (RuntimeError, ValueError):
                pass  # The local vocabulary is still there.
            else:
                if OFF_SCOPE.search(normalize(translated)):
                    return {"status": "INSUFFICIENT_EVIDENCE", "answer": refusal, "citations": [], "evidence": [], "translated_query": translated}
        matches, terms = self._matches(search, french, document, page)
        if translated:  # Each search finds pages that the other one misses.
            english, words = self._matches(translated, False, document, page)
            both = [row for pair in zip_longest(english, matches) for row in pair if row]
            matches, terms = list({row["chunk_id"]: row for row in both}.values())[:6], terms | words
        result = self._answer(question, matches, terms, french, refusal, use_reviewed_answers, use_cloud)
        return result | ({"translated_query": translated} if translated else {})

    def _matches(self, search, french, document, page):
        terms = {term for term in tokenize(search) if len(term) > 1} - STOP_WORDS
        minimum_matches = max(1, min(3, len(terms)) if french else (len(terms) + 1) // 2)
        return [
            row for row in self.index.search(search, top_k=50 if document or page else 10)
            if len(terms.intersection(tokenize(row["text"]))) >= minimum_matches
            and (document is None or row["source_reference"].endswith("/" + document))
            and (page is None or row["page"] == page)
        ][:5], terms

    def _answer(self, question, matches, terms, french, refusal, use_reviewed_answers, use_cloud):
        if not matches:
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": refusal,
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
        if self.llm is None or not use_cloud:
            return {"status": "EVIDENCE_ONLY", "answer": ("Consultez les extraits correspondants ci-dessous." if french
                                                        else "Review the matching PDF passages below."),
                    "citations": [], "evidence": evidence}
        try:
            answer, citations, removed = grounded_answer(question, matches, self.llm, french)  # Six passages of 1200 characters at most.
        except RuntimeError as exc:
            return {"status": "EVIDENCE_ONLY", "answer": ("Groq est indisponible. Consultez les extraits retrouvés." if french
                                                        else "Groq is unavailable. Review the retrieved passages."),
                    "reason": str(exc), "citations": [], "evidence": evidence}
        except (ValueError, PermissionError):
            return {"status": "EVIDENCE_ONLY", "answer": ("La réponse n’a pas satisfait la vérification des citations." if french
                                                        else "The reply failed citation verification. Review the retrieved passages."),
                    "citations": [], "evidence": evidence}
        return {"status": "ANSWERED" if answer else "INSUFFICIENT_EVIDENCE", "answer": answer or refusal,
                "citations": citations, "evidence": evidence} | ({"removed_claims": removed} if removed else {})
