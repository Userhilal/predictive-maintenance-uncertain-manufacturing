"""Software fixtures for page ranking and the multilingual refusal rule."""

from scripts.evaluate_manufacturing_multilingual_rag import best_pages, choose_threshold


def test_dense_results_keep_the_best_passage_per_pdf_page():
    chunks = [{"document_id": "one", "page": page, "chunk_id": chunk_id}
              for page, chunk_id in ((1, "b"), (2, "c"), (1, "a"), (3, "d"))]
    pages = best_pages(chunks, [0.68, 0.63, 0.68, 0.48], 0.6)
    assert list(pages) == [("one", 1), ("one", 2)]
    assert pages[("one", 1)]["chunk_id"] == "a"


def test_threshold_uses_only_unsupported_development_questions():
    class Documents:
        def query(self, question):
            return {"unknown_names": [question]} if question == "unknown code" else {}

    questions = {"answerable": [{"question": "supported"}],
                 "unsupported": [{"question": question} for question in ("unknown code", "off topic", "insufficient")]}
    assert choose_threshold(Documents(), questions, [[0.10], [0.95], [0.56], [0.51]]) == 0.55
