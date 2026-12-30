import hashlib
import json
from pathlib import Path

import pytest

from src.rag.chunking import chunk_page
from src.rag.index import HybridLexicalIndex
from src.rag.ingest import ingest_manifest, load_chunks
from src.rag.pipeline import answer_question
from src.rag.visual_gate import admit_visual_evidence


def _chunk(chunk_id, text, *, confidentiality="PUBLIC", remote=False):
    return {
        "chunk_id": chunk_id,
        "document_id": "doc-" + chunk_id,
        "title": "Maintenance manual",
        "source_reference": "DOC-001",
        "source_owner": "OEM",
        "document_version": "1",
        "license": "Internal permission",
        "rights_evidence": "Permission record R-001",
        "rights_status": "APPROVED",
        "confidentiality": confidentiality,
        "remote_processing_allowed": remote,
        "content_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "page": 2,
        "region": None,
        "extraction_method": "PLAIN_TEXT",
        "ocr_confidence": None,
        "start_char": 0,
        "end_char": len(text),
        "text": text,
    }


def test_chunking_is_deterministic_and_page_preserving():
    text = ("Inspection procedure: check vibration and temperature. " * 20)
    one = chunk_page(
        text, document_id="doc", page=4, title="Manual",
        source_reference="MAN-4", metadata={"license": "approved"},
        max_chars=250, overlap=30,
    )
    two = chunk_page(
        text, document_id="doc", page=4, title="Manual",
        source_reference="MAN-4", metadata={"license": "approved"},
        max_chars=250, overlap=30,
    )
    assert one == two
    assert len(one) > 1
    assert all(row["page"] == 4 for row in one)
    assert len({row["chunk_id"] for row in one}) == len(one)


def test_hybrid_lexical_retrieval_ranks_relevant_evidence():
    chunks = [
        _chunk("a", "Hydraulic pump inspection includes checking pressure and leaks."),
        _chunk("b", "Electrical cabinet inspection includes checking voltage and wiring."),
    ]
    result = HybridLexicalIndex(chunks).search("hydraulic pump pressure", top_k=2)
    assert result[0]["chunk_id"] == "a"
    assert result[0]["retrieval"]["bm25_score"] > 0
    assert result[0]["retrieval"]["tfidf_cosine"] > 0


class _FakeLLM:
    is_local = True

    def __init__(self, payload):
        self.payload = payload
        self.called = False

    def generate(self, messages):
        self.called = True
        return json.dumps(self.payload)


def test_answer_citations_must_be_retrieved_and_traceable():
    chunks = [_chunk("allowed", "Hydraulic pressure must be checked during inspection.")]
    llm = _FakeLLM({
        "status": "ANSWERED",
        "answer": "Check hydraulic pressure.",
        "citation_ids": ["allowed"],
    })
    result = answer_question("How to inspect hydraulic pressure?", chunks, llm)
    assert result["status"] == "ANSWERED"
    assert result["citations"][0]["chunk_id"] == "allowed"
    assert result["human_review_required"] is True

    bad = _FakeLLM({
        "status": "ANSWERED",
        "answer": "Invented answer.",
        "citation_ids": ["not-retrieved"],
    })
    with pytest.raises(ValueError, match="not retrieved"):
        answer_question("How to inspect hydraulic pressure?", chunks, bad)


def test_no_matching_evidence_does_not_call_llm():
    llm = _FakeLLM({"status": "ANSWERED", "answer": "x", "citation_ids": ["x"]})
    result = answer_question("quantum telescope", [
        _chunk("a", "Hydraulic pressure and pump inspection.")
    ], llm)
    assert result["status"] == "INSUFFICIENT_EVIDENCE"
    assert llm.called is False


def test_current_vision_contract_is_blocked_from_rag():
    current = {
        "schema": "visual-evidence-v1",
        "content_sha256": "a" * 64,
        "provenance": "caller supplied, unverified",
        "rights": "UNVERIFIED",
        "rag_index_allowed": False,
        "transmission_allowed": False,
    }
    with pytest.raises(PermissionError):
        admit_visual_evidence(current)


def test_ingest_manifest_plain_text_is_rights_gated_and_hash_checked(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    doc = corpus / "manual.txt"
    doc.write_text("Inspect the pump housing and record the measured vibration.", encoding="utf-8")
    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({
        "schema": "rag-source-manifest-v1",
        "documents": [{
            "path": "manual.txt",
            "title": "Pump manual",
            "source_reference": "OEM-MANUAL-001",
            "source_owner": "OEM",
            "document_version": "2026-01",
            "license": "Permission granted for internal academic use",
            "rights_evidence": "Written permission reference PERM-001",
            "rights_status": "APPROVED",
            "confidentiality": "INTERNAL",
            "remote_processing_allowed": False,
        }],
    }), encoding="utf-8")
    output = tmp_path / "index"
    report = ingest_manifest(manifest, corpus, output)
    chunks, loaded = load_chunks(output)
    assert report["document_count"] == 1
    assert report["chunk_count"] == 1
    assert loaded["chunks_sha256"]
    assert chunks[0]["title"] == "Pump manual"
    assert chunks[0]["confidentiality"] == "INTERNAL"

    manifest_data = json.loads(manifest.read_text(encoding="utf-8"))
    manifest_data["documents"][0]["rights_status"] = "UNVERIFIED"
    bad_manifest = tmp_path / "bad.json"
    bad_manifest.write_text(json.dumps(manifest_data), encoding="utf-8")
    with pytest.raises(PermissionError):
        ingest_manifest(bad_manifest, corpus, tmp_path / "bad-index")


def test_remote_llm_cannot_receive_internal_evidence():
    chunks = [_chunk(
        "internal",
        "The internal maintenance procedure says inspect the pump.",
        confidentiality="INTERNAL",
        remote=False,
    )]

    class RemoteFake:
        is_local = False

        def generate(self, messages):
            raise AssertionError("Remote LLM must not be called")

    with pytest.raises(PermissionError, match="not approved for remote"):
        answer_question("What does the maintenance procedure say?", chunks, RemoteFake())


def test_a_french_question_becomes_english_ideas_and_names_the_words_it_does_not_know():
    from src.rag import french

    vocabulary = {"motor", "cause", "plus", "bearing", "drill", "bit"}
    assert french.concepts("What causes motor failure?", vocabulary) is None
    assert french.concepts("Comment vérifier les purgeurs de vapeur ?", vocabulary) == [("steam trap",)]
    ideas = french.concepts("Pourquoi un foret usé chauffe-t-il ?", vocabulary)
    assert ("drill bit", "drill") in ideas and ("worn", "dull") in ideas and any("overheat" in idea for idea in ideas)
    assert french.concepts("La tension de la courroie", vocabulary) == [("tension",), ("belt",)]
    assert french.unlisted(french.concepts("Quel vérin pour ce moteur ?", vocabulary), vocabulary) == ["verin"]


def test_a_verb_in_any_form_and_a_word_written_almost_the_same_are_understood():
    """On 30 new questions, 9 French ones out of 11 found nothing: « laisser », « économisé » and « systèmes » counted against the answer."""
    from src.rag import french

    vocabulary = {"system", "motor", "energy", "steam", "trap", "plant", "electrical"}
    assert french.equivalents("economise") == french.equivalents("economisent") == french.equivalents("economiser") == "save|saving"
    assert french.cognate("systeme", vocabulary) == french.cognate("systemes", vocabulary) == "system"
    assert french.cognate("actuelle", {"actual"}) is None  # « Actuelle » means "current".
    assert french.concepts("Pourquoi le purgeur finit-il par laisser passer de la vapeur ?", vocabulary) == [("steam trap", "trap"), ("steam", "vapor")]
    ideas = french.concepts("Comment préparer un tajine dans cette usine ?", vocabulary)
    assert french.unlisted(ideas, vocabulary) == ["preparer", "tajine"]  # An unknown subject still counts against a match.


def test_every_entry_of_the_french_glossary_can_match():
    """The words are looked up one by one: an entry of two words among them would never be found."""
    from src.rag import french

    assert not [word for word in french.WORDS if " " in word] and all(" " in words or "'" in words for words in french.EXPRESSIONS)
    vocabulary = {"receiver", "motor", "peak", "off"}
    assert ("receiver",) in french.concepts("À quoi sert le réservoir tampon ?", vocabulary)


@pytest.mark.skipif(not (Path(__file__).resolve().parents[2] / "data/processed/rag/manufacturing/index").exists(), reason="the manuals index is not built locally")
def test_a_question_about_nothing_gets_no_page():
    from src.rag.manufacturing import ManufacturingDocuments
    manuals = ManufacturingDocuments()
    for question in ("Is it normal?", "Est-ce que cela suffit ?", "Could it be possible?"):
        assert manuals.query(question)["status"] == "INSUFFICIENT_EVIDENCE", question


@pytest.mark.skipif(not (Path(__file__).resolve().parents[2] / "data/processed/rag/manufacturing/index").exists(), reason="the manuals index is not built locally")
def test_the_measured_quality_of_the_served_search_does_not_go_down():
    import json

    from scripts import evaluate_rag_final_audit as audit
    from src.rag.manufacturing import ManufacturingDocuments
    manuals = ManufacturingDocuments()
    for source, found, refused in ((audit.QUESTIONS, 24, 12), (audit.CONTROL, 13, 12), (audit.ACCEPTANCE, 15, 10), (audit.ACCEPTANCE_CONTROL, 9, 8)):
        measured = audit.summary(audit.measure(manuals, json.loads(source.read_text(encoding="utf-8"))))
        assert measured["page_in_first_five"]["right"] >= found and measured["refused_when_absent"]["right"] == refused
