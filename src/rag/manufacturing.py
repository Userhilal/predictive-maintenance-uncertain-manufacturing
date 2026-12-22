"""Manufacturing documents: page evidence and reviewed guidance per failure mode.

A separate collection from the SCANIA papers. Nothing here generates text: search returns
passages, and guidance statements load only when their quotation is on the cited page.
"""
import json
import re
import unicodedata
from math import ceil
from pathlib import Path

from .index import HybridLexicalIndex, tokenize
from .ingest import load_chunks, sha256_file
from .scania import STOP_WORDS, snippet
from .scania_query import normalize

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "configs/manufacturing_rag_sources.json"
GUIDANCE = ROOT / "configs/manufacturing_guidance.json"
DEFAULT_INDEX = ROOT / "data/processed/rag/manufacturing/index"
ROLES = ("possible_cause", "inspection", "measurement", "prevention", "action", "repair_or_replace", "safety")
NO_RECOMMENDATION = "Aucune recommandation vérifiée dans les documents approuvés."
# Common French maintenance terms, so an operator can search the English corpus.
FRENCH = {
    "usure": "wear", "outil": "tool", "foret": "drill bit", "couple": "torque", "surchauffe": "overheating",
    "chaleur": "heat", "temperature": "temperature", "moteur": "motor", "moteurs": "motors",
    "roulement": "bearing", "roulements": "bearings", "surcharge": "overload", "alignement": "alignment",
    "vibration": "vibration", "vibrations": "vibration", "lubrification": "lubrication",
    "refroidissement": "cooling", "ventilation": "ventilation", "tension": "voltage",
    "thermographie": "thermography", "courroie": "belt", "courroies": "belts", "maintenance": "maintenance",
    "outils": "tools", "forets": "drill bits", "usee": "worn", "usees": "worn",
    "emousse": "dull", "coupe": "cutting", "percage": "drilling", "broche": "spindle", "vitesse": "speed",
    "machine": "machine", "machines": "machines", "equipement": "equipment", "equipements": "equipment",
    "chauffe": "overheating", "chauffer": "overheating", "surchauffer": "overheating", "surchauffes": "overheating",
    "poussiere": "dust", "poussieres": "dust", "salete": "dirt", "humidite": "moisture", "corrosion": "corrosion",
    "defaut": "fault", "defauts": "faults", "panne": "failure", "pannes": "failures", "defaillance": "failure",
    "defaillances": "failures", "cause": "cause", "causes": "causes", "effet": "effect", "effets": "effects",
    "avantage": "advantage", "avantages": "advantages", "inconvenient": "disadvantage", "inconvenients": "disadvantages",
    "preventive": "preventive", "preventif": "preventive", "predictive": "predictive", "previsionnelle": "predictive",
    "reactive": "reactive", "corrective": "reactive", "entretien": "maintenance", "inspection": "inspection",
    "huile": "oil", "graisse": "grease", "lubrifiant": "lubricant", "lubrifier": "lubricate", "graisser": "lubricate",
    "analyse": "analysis", "mesure": "measurement", "mesurer": "measure", "surveiller": "monitor", "surveillance": "monitoring",
    "detecter": "detect", "detecte": "detect", "detecteur": "detector", "ultrason": "ultrasonic", "ultrasons": "ultrasonic",
    "bruit": "noise", "bruyant": "noisy", "bruyante": "noisy", "pompe": "pump", "pompes": "pumps",
    "ventilateur": "fan", "ventilateurs": "fans", "compresseur": "compressor", "compresseurs": "compressors",
    "chaudiere": "boiler", "chaudieres": "boilers", "purgeur": "steam trap", "purgeurs": "steam traps", "vapeur": "steam",
    "fuite": "leak", "fuites": "leaks", "air": "air", "comprime": "compressed", "filtre": "filter", "filtres": "filters",
    "arbre": "shaft", "accouplement": "coupling", "desalignement": "misalignment",
    "desequilibre": "unbalance", "isolation": "insulation", "isolant": "insulation", "rendement": "efficiency",
    "remplacer": "replace", "remplacement": "replacement", "rebobiner": "rewinding", "rebobinage": "rewinding",
    "nettoyer": "clean", "nettoyage": "cleaning", "debrancher": "disconnect", "deconnecter": "disconnect", "securite": "safety",
    "petit": "small", "petits": "small", "exces": "excess", "cavitation": "cavitation",
}
# Words that only shape a French sentence. The manuals are in English, so counting them would refuse most real questions.
# A French word that is neither here nor above still counts against a match. Words written the same in English with another
# meaning (use, joint, charge, pour, comment) are left out, or handled below, so that English questions keep their results.
FRENCH_SENTENCE = frozenset(
    "les des une aux dans sur sous avec sans par pas plus moins que qui quoi dont quel quelle quels quelles est sont etre "
    "cette ces son ses leur leurs nos vos mon mes notre votre elle elles ils nous vous combien pourquoi quand "
    "faut peut peuvent doit doivent faire fait sert servir dit dire disent indique indiquer manuel manuels "
    "verifier controler prevoir reduire eviter avant apres lors entre tres bien aussi afin".split())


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
        pages = {}
        for row in chunks:
            source = by_digest.get(row["document_id"])
            if source is None or not 1 <= row["page"] <= source["page_count"]:
                raise ValueError("The manufacturing index holds an unapproved passage.")
            pages.setdefault((source["path"], row["page"]), []).append(flat(row["text"]))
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
        # Without its accent, "usé" would become the English "use".
        asked = tokenize(normalize(re.sub(r"\busés?\b", "usee", unicodedata.normalize("NFC", question.casefold()))))
        if FRENCH_SENTENCE & set(asked):
            asked = [word for word in asked if word not in ("comment", "pour")]
        french = FRENCH | ({"tension": "tension"} if {"courroie", "courroies"} & set(asked) else {})  # Of a belt, not electrical.
        words = [french.get(word, word) for word in asked]
        search = " ".join(words)
        terms = {term for term in tokenize(search) if len(term) > 2} - STOP_WORDS - FRENCH_SENTENCE
        stems = {stem(term) for term in terms}
        # At least 60% of the question's words, and two of them when it has two, must be in a passage.
        needed = max(min(2, len(stems)), ceil(0.6 * len(stems)))
        matches = [] if unknown or not stems else [
            row for row in self.index.search(search, top_k=12)
            if len(stems & {stem(word) for word in tokenize(row["text"])}) >= needed][:5]
        if not matches:
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": NO_RECOMMENDATION, "citations": [], "evidence": [],
                    "unknown_names": unknown}
        return {"status": "EVIDENCE_ONLY", "answer": "Consultez les pages correspondantes ci-dessous.", "citations": [],
                "evidence": [{field: row[field] for field in
                              ("chunk_id", "title", "source_reference", "page", "license")}
                             | {"snippet": snippet(row["text"], terms)} for row in matches]}


def unavailable(modes):
    return [{"mode": mode, "status": "NO_VERIFIED_RECOMMENDATION", "evidence": [],
             "message": "L'index documentaire n'est pas construit : aucune recommandation ne peut être vérifiée."}
            for mode in modes]
