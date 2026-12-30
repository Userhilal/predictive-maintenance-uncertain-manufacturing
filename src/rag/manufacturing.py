"""Manufacturing documents: page evidence and reviewed guidance per failure mode.

A separate collection from the SCANIA papers. Nothing here generates text: search returns
passages, and guidance statements load only when their quotation is on the cited page.
"""
import hashlib
import json
import os
import re
from math import ceil
from pathlib import Path

from . import french
from .index import HybridLexicalIndex, tokenize
from .ingest import load_chunks, sha256_file
from .scania import STOP_WORDS, snippet
from .scania_query import normalize

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "configs/manufacturing_rag_sources.json"
GUIDANCE = ROOT / "configs/manufacturing_guidance.json"
DEFAULT_INDEX = ROOT / "data/processed/rag/manufacturing/index"
ROLES = ("possible_cause", "inspection", "measurement", "prevention", "action", "repair_or_replace", "safety")
TOP = 12  # Passages ranked before the check of their words.
# Words of an English question that name no subject. « Can you tell me more about this? » asks for nothing that a manual holds.
ASKING = {"about", "tell", "more", "know", "want", "need", "please", "explain", "happen", "happens", "mean", "means", "normal", "possible", "same",
          "should", "would", "could", "must", "might", "shall"}
NO_RECOMMENDATION = "Aucune recommandation vérifiée dans les documents approuvés."
SOURCE_FIELDS = ("title", "source_reference", "source_owner", "document_version", "license", "rights_status",
                 "rights_evidence", "confidentiality", "remote_processing_allowed")


def flat(text):
    return " ".join(text.split())


def stem(word):
    """Fold regular plurals, so that "bearings" also matches "bearing"."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def names(question):
    """Proper names and codes: a capital after the first word, or a digit."""
    words = re.findall(r"[^\W_]+", question)
    return [w for i, w in enumerate(words) if any(map(str.isdigit, w)) or (i and w[0].isupper() and len(w) > 2)]


class ManufacturingDocuments:
    def __init__(self, index_dir=DEFAULT_INDEX):
        manifest = json.loads(SOURCES.read_text(encoding="utf-8"))
        chunks, report = load_chunks(index_dir)
        if report["source_manifest_sha256"] != sha256_file(SOURCES):
            raise ValueError("The manufacturing index does not match the approved source manifest.")
        self.sources = manifest["documents"]
        by_digest = {row["content_sha256"]: row for row in self.sources}
        self.sources_by_digest = by_digest
        pages = {}
        seen = set()
        for row in chunks:
            source = by_digest.get(row["document_id"])
            page, digest = row["page"], row["document_id"]
            key = f"{digest}|{page}|{row['start_char']}|{row['end_char']}|{row['text']}"
            chunk_id = hashlib.sha256(key.encode()).hexdigest()
            if (source is None or type(page) is not int or not 1 <= page <= source["page_count"]
                    or row.get("content_sha256") != digest or row["chunk_id"] != chunk_id or chunk_id in seen
                    or any(row.get(field) != source.get(field) for field in SOURCE_FIELDS)):
                raise ValueError("The manufacturing index holds an unapproved passage.")
            seen.add(chunk_id)
            pages.setdefault((source["path"], page), []).append(flat(row["text"]))
        expected_pages = {(source["path"], page) for source in self.sources
                          for page in range(1, source["page_count"] + 1)
                          if page not in source.get("pages_without_text", [])}
        if pages.keys() != expected_pages:
            raise ValueError("The manufacturing index does not cover the approved PDF pages.")
        self.index = HybridLexicalIndex(chunks)
        self.vocabulary = {stem(word) for row in chunks for word in tokenize(row["text"])}
        guidance = json.loads(GUIDANCE.read_text(encoding="utf-8"))
        self.scope = guidance["scope"]
        by_path = {row["path"]: row for row in self.sources}
        self.guidance = {}
        for mode, entries in guidance["modes"].items():
            self.guidance[mode] = []
            for entry in entries:
                texts = pages.get((entry["document"], entry["page"]), [])
                if entry["role"] not in ROLES or not any(entry["quote"] in text for text in texts):
                    raise ValueError(f"Guidance quotation not found: {mode}, {entry['document']} p. {entry['page']}")
                source = by_path[entry["document"]]
                self.guidance[mode].append({
                    "role": entry["role"], "statement": entry["statement"], "quote": entry["quote"],
                    "title": source["title"], "page": entry["page"],
                    "source_reference": source["source_reference"],
                    "content_sha256": source["content_sha256"]})

    def status(self):
        return {"status": "DOCUMENT_RETRIEVAL_AVAILABLE", "collection": "manufacturing",
                "document_count": len(self.sources),
                "page_count": sum(row["page_count"] for row in self.sources),
                "documents": self.sources, "retrieval": {"method": "BM25_TFIDF_RRF"}}

    def recommend(self, modes):
        return [{"mode": mode, "status": "DOCUMENTED" if self.guidance[mode] else "NO_VERIFIED_RECOMMENDATION",
                 "message": self.scope if self.guidance[mode] else NO_RECOMMENDATION,
                 "evidence": self.guidance[mode]} for mode in modes]

    def query(self, question):
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 600:
            raise ValueError("Saisissez une question de 1 à 600 caractères.")
        # A name or code that no document contains cannot be answered from them.
        unknown = [name for name in names(question)
                   if not {stem(word) for word in tokenize(normalize(name))} & self.vocabulary]
        ideas = french.concepts(question, self.vocabulary)
        missing = french.unlisted(ideas, self.vocabulary) if ideas and not unknown else []
        written = {normalize(word.casefold()): word for word in re.findall(r"[^\W_]+", question)}
        missing = [written.get(word, word) for word in missing]  # With the accents of the person.
        if ideas is None:
            ideas = [(term,) for term in dict.fromkeys(tokenize(normalize(question))) if len(term) > 2 and term not in STOP_WORDS | ASKING]
            search = normalize(question)
        else:
            search = " ".join(dict.fromkeys(" ".join(english for idea in ideas for english in idea).split()))
        # Each idea is held by a passage when all the words of one of its equivalents are there.
        wanted = {frozenset(frozenset(stem(word) for word in english.split()) for english in idea) for idea in ideas}
        # At least 60% of the question's ideas, and two of them when it has two, must be in a passage. A word that the search
        # cannot understand counts twice, because it may be the real subject of the question.
        needed = max(min(2, len(wanted)), ceil(0.6 * (len(wanted) + len(missing))))

        def held(row):
            words = {stem(word) for word in tokenize(row["text"])}
            return sum(any(english <= words for english in idea) for idea in wanted)
        terms = {word for idea in ideas for english in idea for word in english.split()}
        matches = [] if unknown or not wanted else [row for row in self.index.search(search, top_k=TOP) if held(row) >= needed][:5]
        if not matches:
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": NO_RECOMMENDATION, "citations": [], "evidence": [],
                    "unknown_names": unknown, "untranslated": missing}
        return {"status": "EVIDENCE_ONLY", "answer": "Consultez les pages correspondantes ci-dessous.", "citations": [],
                "untranslated": missing,
                "evidence": [self.evidence(row, snippet(row["text"], terms)) for row in matches]}

    def evidence(self, row, quotation):
        fields = ("chunk_id", "title", "source_reference", "page", "license", "content_sha256",
                  "extraction_method", "ocr_confidence", "region")
        return {field: row[field] for field in fields} | {
            "document": self.sources_by_digest[row["document_id"]]["path"], "snippet": quotation,
        }


def unavailable(modes):
    return [{"mode": mode, "status": "NO_VERIFIED_RECOMMENDATION", "evidence": [],
             "message": "L'index documentaire n'est pas construit : aucune recommandation ne peut être vérifiée."}
            for mode in modes]


def from_environment():
    """Explicit opt-in only. The lexical implementation remains the default."""
    baseline = ManufacturingDocuments()
    path = os.getenv("MANUFACTURING_RAG_CONFIG", "").strip()
    if not path:
        return baseline
    from .multilingual import DenseIndex, EncoderClient, LexicalFallback, MultilingualDocuments
    client = None
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8"))
        if sha256_file(ROOT / config["index"] / "manifest.json") != config["index_manifest_sha256"]:
            raise ValueError("L'empreinte de l'index multilingue a changé.")
        chunks, report = load_chunks(DEFAULT_INDEX)
        client = EncoderClient()
        dense = DenseIndex(ROOT / config["index"], chunks, report["chunks_sha256"], client)
        if config.get("engine_version") == "round2":
            from .round2 import Round2Documents
            if config.get("runtime", "float32") != "float32":
                raise ValueError("Le runtime expérimental demandé n'est pas retenu.")
            return Round2Documents(baseline, dense, config)
        return MultilingualDocuments(baseline, dense, config)
    except (OSError, ValueError, KeyError, TypeError, TimeoutError):
        if client is not None:
            client.close()
        return LexicalFallback(baseline)
