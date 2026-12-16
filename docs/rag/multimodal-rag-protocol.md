# Sprint 2 — Document collection and multimodal RAG protocol

## Official workflow alignment

This implementation supports the approved `System Functional Workflow` block **Technical & Company Documents → Multimodal RAG (OCR + LLM)**. It does not replace or simplify the architecture. The retrieval output is intended to provide technical guidance, repair/replacement evidence and company information only when authentic, authorized source documents are supplied.

## Evidence lifecycle

1. A document owner supplies a local PDF, text file, Markdown file or image.
2. The owner records the document in a local `rag-source-manifest.json` with source reference, owner, version, license, written rights evidence and confidentiality.
3. The ingestion gate rejects unapproved rights, unknown licenses, path traversal, unsupported formats and oversized files.
4. PDF pages use native text extraction where available. Scanned PDF pages and images use Tesseract OCR.
5. Each chunk preserves document SHA-256, title, source reference, version, license, rights evidence, page, OCR region and OCR confidence.
6. Local BM25 + sparse TF-IDF lexical retrieval ranks evidence. These are not dense semantic embeddings.
7. A configured local OpenAI-compatible LLM receives only the retrieved evidence and the question.
8. The answer must return exact retrieved chunk IDs. Unknown or missing citations are rejected; insufficient evidence results in abstention.
9. Every answer remains marked for human review.

## Privacy boundary

Current generation uses the fixed Groq Cloud HTTPS endpoint. The server requires an account-visible configured model and `GROQ_ALLOW_PUBLIC_PDF_EXCERPTS=1`. Every selected chunk must be public and approved for transfer in the pinned manifest. Only bounded excerpts and the question are sent. Internal and confidential material stays ineligible.

The local index stores extracted text and provenance under the Git-ignored `data/processed/rag/` path. Original documents are not copied or committed.

## Image and CLIP boundary

OCR of an approved local image is supported. This does not mean that the existing Vision CLIP model is approved for RAG retrieval. The current visual package is `TECHNICAL_DEMO_ONLY`; its evidence contract disables RAG indexing and transmission and carries unverified rights. The adapter rejects that contract. Dense visual retrieval must wait for a rights-cleared image corpus, a validated embedding/index contract and an explicit project approval.

## Acceptance criteria

- [x] Rights-gated local source manifest.
- [x] PDF text extraction and OCR fallback code.
- [x] Image OCR code with page/region/confidence metadata.
- [x] Deterministic evidence chunking.
- [x] BM25 + sparse TF-IDF retrieval.
- [x] Local retrieval by default, with opt-in Groq generation.
- [x] Citation validation and insufficient-evidence abstention.
- [x] Software tests using temporary text fixtures only.
- [x] Official SCANIA Version 2 academic source corpus verified and indexed.
- [ ] Tesseract and language packs installed and version recorded on the owner machine.
- [ ] Actual OCR quality reviewed against source pages.
- [ ] Live Groq text acceptance with owner-local credentials and an account-visible model.
- [x] Small source-backed page retrieval and unsupported-question check.
- [ ] Dense text and visual embeddings approved and integrated.
- [x] Academic retrieval and page-citation workflow exercised in Edge on real approved PDFs.

## Verified SCANIA Version 2 corpus

The [official catalogue](https://researchdata.se/en/catalogue/dataset/2024-34/2) publishes both documents under the Version 2 record, dated 2024-07-03, DOI [10.5878/jvb5-d390](https://doi.org/10.5878/jvb5-d390). The [approved source manifest](../../configs/scania_rag_sources.json) records the original authors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) attribution, the provider's direct PDF links and exact SHA-256 fingerprints. The challenge document also declares its own licence on page 3. Version 3 replaces the manuscript. This workflow pins Version 2.

The official downloads and existing owner-local copies matched byte-for-byte. Native text extraction returned 43 chunks across 13 pages. Extraction normalized Unicode text and removed discretionary hyphens, while chunking preserved physical page numbers and retained source attribution. OCR was unnecessary. The index stores a hash of its approval manifest and checks its chunk bytes, original document IDs, page coverage and citation metadata before enabling the dashboard. Citation links use the immutable Version 2 file and its physical page number.

The dashboard answers two reviewed methodology questions when their exact support is retrieved. Groq must return a short claim, a retrieved passage ID and a quotation that occurs in that passage. A failed or unverifiable response falls back to passages. English and French query normalization preserve the original source language in evidence snippets. Citation and quotation checks establish traceability. The reader still checks whether each passage supports the claim.

The [evaluation script](../../scripts/evaluate_scania_rag.py) passed 11 on-corpus checks: five supported English questions, three supported French questions, and three unsupported questions across the two languages. All eight supported cases retrieved an expected page at rank 1. The two reviewed answers cited challenge pages 2 and 3. The prior local-model trials remain historical. The expanded suite establishes bilingual retrieval and refusal, with live Groq generation and broader factual acceptance pending.

The owner reported a subsequent real Groq answer at `be86da3` using `openai/gpt-oss-20b`. The French question about the last validation readout retrieved an expected source at rank 1 and cited manuscript page 6. This is a single prior live check. In the final acceptance session the Groq key and transfer policy were unavailable, so the new 11-case live evaluation is pending. The evaluator saves latency, citations, verified quotes and machine checks to a local ignored report for human factual review.

Optional local hybrid retrieval adds deterministic corpus-derived TF-IDF/LSA vectors to lexical ranking through weighted reciprocal rank fusion. The vector index fingerprints its source chunks and dimensionality and supports approved document and physical-page filters. On the separate three-question page-judgment set each approach measured Recall@5 1.0 and MRR@5 0.6111. Both also refused the same unsupported question. The data does not establish improved ranking.

For approved owner manuals or policies, supply a separate source manifest containing each actual document SHA-256, rights decision and provenance. Ingest it with the existing local ingestion command. Then run `python -m src.rag.cli query-approved --index $localIndex --manifest $approvedManifest --manifest-sha256 $trustedManifestSha --question $question`. This searches locally and returns source text, page and OCR region. It makes no cloud request.

The actual public challenge PDF page 2 was rendered and processed through English Tesseract. It returned 13 regions and mean block confidence 94.99, including the two prechecked source terms. The rendered source verifies the OCR software path, while acceptance on a genuine scan and a cleared company corpus remains pending. This machine had `eng` and `osd` installed, and lacked `fra`.

**Sprint status:** VERIFIED_REAL for bilingual SCANIA PDF retrieval and documented prior French spot acceptance. IMPLEMENTED_REAL_ACCEPTANCE_PENDING for full live bilingual Groq evaluation and Groq Vision.
