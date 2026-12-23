"""Documents imported by the users: checked, extracted locally, approved by another person, then searchable.

Three collections stay separate: general maintenance, the company's own documents, and the fleet. A
document is never sent to an outside service, and one that is not public is read only by signed-in people.
"""
import json
import os
import re
import subprocess
from hashlib import sha256
from math import ceil
from pathlib import Path
from threading import Lock

from src.agent.guard import injected
from src.registry import ROOT, Unavailable
from src.store import Conflict, _text, now
from .chunking import chunk_page
from .french import equivalents
from .index import HybridLexicalIndex, tokenize
from .manufacturing import stem
from .scania import STOP_WORDS, snippet
from .scania_query import normalize

COLLECTIONS = {"GENERIC": "Maintenance générale", "COMPANY": "Documents de l'entreprise", "FLEET": "Flotte"}
BY_CONTEXT = {"MANUFACTURING": ("GENERIC", "COMPANY"), "SCANIA": ("FLEET",)}
CONFIDENTIALITY = {"PUBLIC": "Public", "INTERNAL": "Interne", "CONFIDENTIAL": "Confidentiel"}
MAX_BYTES = 20 * 1024 * 1024
TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".txt": "text/plain; charset=utf-8"}
UNKNOWN_RIGHTS = re.compile(r"\b(?:inconnu\w*|unknown|je ne sais pas|aucun\w*|none|n/a)\b")
FRENCH_STOP_WORDS = frozenset(
    "les des une aux que qui quoi dont est sont ont pas plus par pour dans sur sous avec sans quel quelle quels quelles comment "
    "pourquoi quand combien faut doit doivent peut etre fait faire cette ces cet son ses nos vos notre votre elle ils elles nous "
    "vous mais donc car lors entre tout tous toute toutes document documents page".split())
# A passage supports a failure mode only when it holds a word of each group.
MODE_WORDS = {
    "TWF": (("usure", "wear"), ("outil", "tool", "foret", "drill", "coupe", "cutting")),
    "HDF": (("chaleur", "surchauffe", "temperature", "heat", "overheating", "overheat"),
            ("refroidissement", "ventilation", "ventilateur", "dissipation", "cooling", "fan", "filtre", "filter")),
    "PWF": (("puissance", "power", "tension", "voltage", "alimentation", "electrique", "electrical"),
            ("moteur", "motor", "variateur", "drive", "broche", "spindle")),
    "OSF": (("surcharge", "overload", "contrainte", "strain", "overstrain"),
            ("couple", "torque", "outil", "tool", "effort", "force", "charge", "load")),
}
TABLES = """
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, title TEXT NOT NULL, collection TEXT NOT NULL, owner TEXT NOT NULL,
  version TEXT NOT NULL, rights TEXT NOT NULL, confidentiality TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('DRAFT','PENDING','APPROVED','REJECTED','WITHDRAWN')), created TEXT NOT NULL, submitted_by TEXT NOT NULL,
  sha256 TEXT, kind TEXT, bytes INTEGER, pages INTEGER, extraction TEXT, decided_by TEXT, decided TEXT, decision_reason TEXT);
CREATE TABLE IF NOT EXISTS passages(document_id INTEGER NOT NULL REFERENCES documents, id TEXT NOT NULL, page INTEGER, text TEXT NOT NULL,
  method TEXT NOT NULL, confidence REAL, suspicious INTEGER NOT NULL, PRIMARY KEY(document_id, id));
CREATE UNIQUE INDEX IF NOT EXISTS one_copy_in_use ON documents(sha256) WHERE status IN ('PENDING','APPROVED');
"""


def stems_of(text):
    return [stem(word) for word in tokenize(normalize(text))]


def readable(diagnosis, user):
    """A saved diagnosis without the references of non-public documents when nobody is signed in.

    Its title, page, version, fingerprint and address are as reserved as its text. Only the existence of a match is told.
    """
    if user or not diagnosis.get("documents"):
        return diagnosis
    return diagnosis | {"documents": [group | {
        "evidence": (public := [row for row in group["evidence"] if row.get("confidentiality") == "PUBLIC"]),
        "reserved": len(public) < len(group["evidence"])} for group in diagnosis["documents"]]}


def kind(data):
    """The file type, from its first bytes. A name or an extension is never trusted."""
    if data.startswith(b"%PDF-"):
        return ".pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        raise ValueError("Envoyez un PDF, une image PNG ou JPEG, ou un texte UTF-8.")
    return ".txt"


def extract(path, suffix):
    """Text by page. PDF and pictures are read in the document environment, in a separate process."""
    if suffix == ".txt":
        return {"page_count": 1, "ocr_engine": None, "pages": [
            {"page": 1, "text": path.read_text(encoding="utf-8-sig"), "method": "PLAIN_TEXT", "confidence": None}]}
    python = os.getenv("MAINTENANCE_RAG_PYTHON") or ROOT / "rag_env/.venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not Path(python).exists():
        raise Unavailable("La lecture des PDF et des images n'est pas installée. Suivez rag_env/README.md.")
    try:
        done = subprocess.run([str(python), "-X", "utf8", "-B", "-m", "src.rag.extract", str(path.resolve())], cwd=ROOT,
                              capture_output=True, timeout=180)
        result = json.loads(done.stdout)
    except subprocess.TimeoutExpired:
        raise ValueError("La lecture du document est trop longue. Découpez-le.") from None
    except json.JSONDecodeError:
        raise ValueError("Ce document n'a pas pu être lu. Il est peut-être abîmé.") from None
    if "error" in result:
        raise ValueError(result["error"])
    return result


class Library:
    def __init__(self, store, reader=extract):
        self.store, self.reader, self.folder = store, reader, store.path.parent / "documents"
        self._reading, self._cache = Lock(), {}
        with store._open() as db:
            db.executescript(TABLES)

    # Import
    def declare(self, values, user):
        """Record what the document is and why it may be used, before any file is received."""
        if not user:
            raise PermissionError("Connectez-vous pour importer un document.")
        if values["collection"] not in tuple(COLLECTIONS) or values["confidentiality"] not in tuple(CONFIDENTIALITY):
            raise ValueError("Choisissez une collection et un niveau de confidentialité de la liste.")
        named = {key: _text(values[key], label, 200) for key, label in (
            ("title", "un titre"), ("owner", "l'auteur ou le propriétaire du document"), ("version", "la version ou la date du document"),
            ("rights", "ce qui autorise son utilisation"))}
        if UNKNOWN_RIGHTS.search(normalize(named["rights"])):
            raise PermissionError("Les droits d'utilisation doivent être établis avant l'import.")
        with self.store._write() as db:
            identifier = db.execute(
                "INSERT INTO documents(title,collection,owner,version,rights,confidentiality,status,created,submitted_by) "
                "VALUES(?,?,?,?,?,?,'DRAFT',?,?)", (named["title"], values["collection"], named["owner"], named["version"],
                                                    named["rights"], values["confidentiality"], now(), user["username"])).lastrowid
            self.store._audit(db, user["username"], "DOCUMENT_DECLARED", f"document:{identifier}", {
                "collection": values["collection"], "confidentiality": values["confidentiality"]})
        return {"document": identifier}

    def receive(self, identifier, data, user):
        """Keep the file, read its text and wait for an approval. Nothing is searchable yet."""
        row = self._row(identifier)
        if not user or row["submitted_by"] != user["username"]:
            raise PermissionError("Seule la personne qui a déclaré ce document peut envoyer son fichier.")
        if row["status"] != "DRAFT":
            raise Conflict("Ce document a déjà reçu son fichier.")
        suffix, digest = kind(data), sha256(data).hexdigest()
        with self.store._open() as db:
            if db.execute("SELECT 1 FROM documents WHERE sha256=? AND status IN ('PENDING','APPROVED')", (digest,)).fetchone():
                raise Conflict("Ce fichier est déjà dans la bibliothèque.")
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / f"{digest}{suffix}"
        path.write_bytes(data)
        with self._reading:  # Text recognition uses a whole processor: one document at a time.
            result = self.reader(path, suffix)
        passages = [chunk for page in result["pages"] for chunk in chunk_page(
            page["text"], document_id=digest, page=page["page"], title=row["title"], source_reference="", metadata={},
            extraction_method=page["method"], ocr_confidence=page["confidence"])]
        if not passages:
            raise ValueError("Aucun texte n'a été trouvé dans ce document.")
        suspicious = sum(injected(chunk["text"]) for chunk in passages)
        read = result["pages"]
        extraction = {"engine": result["ocr_engine"], "pages_with_text": len(read), "passages": len(passages), "suspicious": suspicious,
                      "pages_recognised": sum(page["method"] in ("TESSERACT", "WINDOWS_OCR") for page in read)}
        with self.store._write() as db:
            changed = db.execute("UPDATE documents SET status='PENDING', sha256=?, kind=?, bytes=?, pages=?, extraction=? WHERE id=? AND status='DRAFT'",
                                 (digest, suffix, len(data), result["page_count"], json.dumps(extraction), identifier)).rowcount
            if not changed:
                raise Conflict("Ce document a déjà reçu son fichier.")
            db.executemany("INSERT INTO passages VALUES(?,?,?,?,?,?,?)", [
                (identifier, chunk["chunk_id"], chunk["page"], chunk["text"], chunk["extraction_method"], chunk["ocr_confidence"],
                 injected(chunk["text"])) for chunk in passages])
            self.store._audit(db, user["username"], "DOCUMENT_IMPORTED", f"document:{identifier}", {"sha256": digest, **extraction})
        return {"document": identifier, "status": "PENDING", "pages": result["page_count"], **extraction}

    def decide(self, identifier, decision, reason, user):
        """APPROVED or REJECTED for a waiting document, WITHDRAWN for one in use."""
        if not user or user["role"] != "approver":
            raise PermissionError("Seul un approbateur connecté peut décider.")
        allowed = {"PENDING": ("APPROVED", "REJECTED"), "APPROVED": ("WITHDRAWN",)}
        reason = _text(reason, "un motif")
        with self.store._write() as db:
            row = db.execute("SELECT status, submitted_by FROM documents WHERE id=?", (identifier,)).fetchone()
            if row is None:
                raise ValueError("Ce document n'existe pas.")
            if decision not in ("APPROVED", "REJECTED", "WITHDRAWN"):
                raise ValueError("Choisissez approuver, refuser ou retirer.")
            if decision not in allowed.get(row["status"], ()):
                raise Conflict("Ce document a déjà changé d'état. Rechargez la liste.")
            if decision == "APPROVED" and row["submitted_by"] == user["username"]:
                raise PermissionError("Une autre personne doit valider votre document.")
            db.execute("UPDATE documents SET status=?, decided_by=?, decided=?, decision_reason=? WHERE id=?",
                       (decision, user["username"], now(), reason, identifier))
            self.store._audit(db, user["username"], f"DOCUMENT_{decision}", f"document:{identifier}", {"reason": reason})
        return {"document": identifier, "status": decision}

    # Reading
    def _row(self, identifier):
        with self.store._open() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ValueError("Ce document n'existe pas.")
        return dict(row)

    def readable(self, row, user):
        """A waiting document is read by its author and by approvers. A document in use follows its confidentiality."""
        if row["status"] == "APPROVED":
            return bool(user) or row["confidentiality"] == "PUBLIC"
        return bool(user) and (user["role"] == "approver" or row["submitted_by"] == user["username"])

    def list(self, user):
        with self.store._open() as db:
            rows = [dict(row) for row in db.execute("SELECT * FROM documents WHERE status<>'DRAFT' ORDER BY status<>'PENDING', id DESC LIMIT 200")]
        return {"collections": COLLECTIONS, "confidentiality": CONFIDENTIALITY, "maximum_bytes": MAX_BYTES, "documents": [
            row | {"extraction": json.loads(row["extraction"])} for row in rows if self.readable(row, user)]}

    def file(self, identifier, user):
        row = self._row(identifier)
        if row["status"] == "DRAFT" or not self.readable(row, user):
            raise PermissionError("Connectez-vous avec un compte autorisé pour lire ce document.")
        data = (self.folder / f"{row['sha256']}{row['kind']}").read_bytes()
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("Ce fichier a changé depuis son import. Il ne peut plus servir de preuve.")
        return data, TYPES[row["kind"]]

    def page(self, identifier, page, user):
        """The extracted text of one page, so that a citation can be compared with the original."""
        row = self._row(identifier)
        if row["status"] == "DRAFT" or not self.readable(row, user):
            raise PermissionError("Connectez-vous avec un compte autorisé pour lire ce document.")
        with self.store._open() as db:
            passages = [dict(p) for p in db.execute("SELECT id, text, method, confidence, suspicious FROM passages WHERE document_id=? AND page=? "
                                                    "ORDER BY rowid", (identifier, page))]
        if not passages:
            raise ValueError("Cette page ne contient aucun texte.")
        return {"document": identifier, "title": row["title"], "page": page, "pages": row["pages"], "sha256": row["sha256"], "passages": passages}

    # Search
    def _passages(self, collections, user):
        marks = ",".join("?" * len(collections))
        with self.store._open() as db:
            key = tuple(row[0] for row in db.execute(
                f"SELECT id FROM documents WHERE status='APPROVED' AND collection IN ({marks}) "
                + ("" if user else "AND confidentiality='PUBLIC' ") + "ORDER BY id", collections))
            if key not in self._cache:
                rows = [dict(row) for row in db.execute(
                    "SELECT p.id AS chunk_id, p.document_id, p.page, p.text AS original, p.method, p.confidence, d.title, d.collection, "
                    f"d.confidentiality, d.version, d.sha256 FROM passages p JOIN documents d ON d.id=p.document_id WHERE p.document_id IN ({','.join('?' * len(key))}) "
                    "AND NOT p.suspicious", key)]
                for row in rows:
                    row["text"], row["stems"] = normalize(row["original"]), set(stems_of(row["original"]))
                self._cache = {key: HybridLexicalIndex(rows) if rows else None}  # Only the current list is worth keeping.
            return self._cache[key]

    @staticmethod
    def _evidence(row, stems):
        return {key: row[key] for key in ("chunk_id", "document_id", "title", "version", "collection", "confidentiality", "page", "sha256")} | {
            "snippet": snippet(row["original"], stems, split=stems_of), "recognised_text": row["method"] in ("TESSERACT", "WINDOWS_OCR"),
            "confidence": row["confidence"], "source_reference": f"/api/documents/file?id={row['document_id']}#page={row['page']}"}

    def query(self, question, context, user=None):
        """Passages that hold most of the question's words, in French or in English. No text is generated."""
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 600:
            raise ValueError("Saisissez une question de 1 à 600 caractères.")
        words = [word for word in dict.fromkeys(tokenize(normalize(question))) if len(word) > 2 and word not in STOP_WORDS | FRENCH_STOP_WORDS]
        english = {word: tokenize((equivalents(word) or "").replace("|", " ")) for word in words}
        groups = [{stem(word), *map(stem, english[word])} for word in words]
        index = self._passages(BY_CONTEXT[context], user)
        found = []
        if index and groups:
            needed = max(min(2, len(groups)), ceil(.6 * len(groups)))
            search = " ".join([*words, *(part for word in words for part in english[word])])
            found = [row for row in index.search(search, top_k=20) if sum(bool(group & row["stems"]) for group in groups) >= needed][:5]
        if not found:
            return {"status": "INSUFFICIENT_EVIDENCE", "answer": "Aucun document importé et approuvé ne répond à cette question.", "evidence": [], "citations": []}
        return {"status": "EVIDENCE_ONLY", "answer": "Consultez les pages correspondantes ci-dessous.", "citations": [],
                "evidence": [self._evidence(row, set().union(*groups)) for row in found]}

    def holds(self, context, user=None):
        """Whether this person can search at least one approved document for this activity."""
        return self._passages(BY_CONTEXT[context], user) is not None

    def for_modes(self, modes, user=None):
        """Passages of the imported documents that mention a predicted failure. A person still judges them.

        The text of a document that is not public is left out, because a report can be read without an account.
        """
        index, result = self._passages(BY_CONTEXT["MANUFACTURING"], user), []
        for mode in modes:
            groups = [{stem(word) for word in group} for group in MODE_WORDS.get(mode, ())]
            found = [] if not index or not groups else [
                row for row in index.search(" ".join(word for group in MODE_WORDS[mode] for word in group), top_k=20)
                if all(group & row["stems"] for group in groups)][:3]
            result.append({"mode": mode, "evidence": [
                evidence if evidence["confidentiality"] == "PUBLIC" else evidence | {"snippet": None}
                for evidence in (self._evidence(row, set().union(*groups)) for row in found)]})
        return result
