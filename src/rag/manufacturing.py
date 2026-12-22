"""Manufacturing documents: page evidence and reviewed guidance per failure mode.

A separate collection from the SCANIA papers. Nothing here generates text: search returns
passages, and guidance statements load only when their quotation is on the cited page.
"""
import json
from pathlib import Path

from .index import HybridLexicalIndex, tokenize
from .ingest import load_chunks, sha256_file
from .scania import STOP_WORDS, snippet
from .scania_query import normalize

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "configs/manufacturing_rag_sources.json"
GUIDANCE = ROOT / "configs/manufacturing_guidance.json"
DEFAULT_INDEX = ROOT / "data/processed/rag/manufacturing/index"
ROLES = ("possible_cause", "inspection", "action")
NO_RECOMMENDATION = "No verified recommendation is available in the approved documents."
# Common French maintenance terms, so an operator can search the English corpus.
FRENCH = {
    "usure": "wear", "outil": "tool", "foret": "drill bit", "couple": "torque", "surchauffe": "overheating",
    "chaleur": "heat", "temperature": "temperature", "moteur": "motor", "moteurs": "motors",
    "roulement": "bearing", "roulements": "bearings", "surcharge": "overload", "alignement": "alignment",
    "vibration": "vibration", "vibrations": "vibration", "lubrification": "lubrication",
    "refroidissement": "cooling", "ventilation": "ventilation", "tension": "voltage",
    "thermographie": "thermography", "courroie": "belt", "maintenance": "maintenance",
}


def flat(text):
    return " ".join(text.split())


class ManufacturingDocuments:
    def __init__(self, index_dir=DEFAULT_INDEX):
        manifest = json.loads(SOURCES.read_text(encoding="utf-8"))
        chunks, report = load_chunks(index_dir)
        if report["source_manifest_sha256"] != sha256_file(SOURCES):
            raise ValueError("The manufacturing index does not match the approved source manifest.")
        self.sources = manifest["documents"]
        by_digest = {row["content_sha256"]: row for row in self.sources}
        pages = {}
        for row in chunks:
            source = by_digest.get(row["document_id"])
            if source is None or not 1 <= row["page"] <= source["page_count"]:
                raise ValueError("The manufacturing index holds an unapproved passage.")
            pages.setdefault((source["path"], row["page"]), []).append(flat(row["text"]))
        self.index = HybridLexicalIndex(chunks)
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
            raise ValueError("Enter a question of 1–600 characters")
        words = [FRENCH.get(word, word) for word in tokenize(normalize(question))]
        search = " ".join(words)
        terms = {term for term in tokenize(search) if len(term) > 2} - STOP_WORDS
        needed = max(1, (len(terms) + 1) // 2)
        matches = [row for row in self.index.search(search, top_k=12)
                   if terms and len(terms.intersection(tokenize(row["text"]))) >= needed][:5]
        if not matches:
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": NO_RECOMMENDATION, "citations": [], "evidence": []}
        return {"status": "EVIDENCE_ONLY", "answer": "Review the matching pages below.", "citations": [],
                "evidence": [{field: row[field] for field in
                              ("chunk_id", "title", "source_reference", "page", "license")}
                             | {"snippet": snippet(row["text"], terms)} for row in matches]}


def unavailable(modes):
    return [{"mode": mode, "status": "NO_VERIFIED_RECOMMENDATION", "evidence": [],
             "message": "The manufacturing document index is not built, so no recommendation can be verified."}
            for mode in modes]
