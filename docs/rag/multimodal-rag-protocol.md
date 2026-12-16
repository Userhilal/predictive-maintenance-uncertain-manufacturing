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

The default LLM client accepts loopback endpoints only. A remote endpoint requires explicit configuration and `RAG_ALLOW_REMOTE_LLM=1`. The pipeline additionally checks that every retrieved document is `PUBLIC` and explicitly allows remote processing. `INTERNAL` and `CONFIDENTIAL` sources are never sent remotely.

The local index stores extracted text and provenance under the Git-ignored `data/processed/rag/` path. Original documents are not copied or committed.

## Image and CLIP boundary

OCR of an approved local image is supported. This does not mean that the existing Vision CLIP model is approved for RAG retrieval. The current visual package is `TECHNICAL_DEMO_ONLY`; its evidence contract disables RAG indexing and transmission and carries unverified rights. The adapter rejects that contract. Dense visual retrieval must wait for a rights-cleared image corpus, a validated embedding/index contract and an explicit project approval.

## Acceptance criteria

- [x] Rights-gated local source manifest.
- [x] PDF text extraction and OCR fallback code.
- [x] Image OCR code with page/region/confidence metadata.
- [x] Deterministic evidence chunking.
- [x] BM25 + sparse TF-IDF retrieval.
- [x] Local-only LLM adapter by default.
- [x] Citation validation and insufficient-evidence abstention.
- [x] Software tests using temporary text fixtures only.
- [x] Official SCANIA Version 2 academic source corpus verified and indexed.
- [ ] Tesseract and language packs installed and version recorded on the owner machine.
- [ ] Actual OCR quality reviewed against source pages.
- [x] Local Ollama answer path exercised with a verified citation and fallback.
- [x] Small source-backed page retrieval and unsupported-question check.
- [ ] Dense text and visual embeddings approved and integrated.
- [x] Academic retrieval and page-citation workflow exercised in Edge on real approved PDFs.

## Verified SCANIA Version 2 corpus

The [official catalogue](https://researchdata.se/en/catalogue/dataset/2024-34/2) publishes both documents under the Version 2 record, dated 2024-07-03, DOI [10.5878/jvb5-d390](https://doi.org/10.5878/jvb5-d390). The [approved source manifest](../../configs/scania_rag_sources.json) records the original authors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) attribution, the provider's direct PDF links and exact SHA-256 fingerprints. The challenge document also declares its own licence on page 3. Version 3 replaces the manuscript. This workflow pins Version 2.

The official downloads and existing owner-local copies matched byte-for-byte. Native text extraction returned 43 chunks across 13 pages. Extraction normalized Unicode text and removed discretionary hyphens, while chunking preserved physical page numbers and retained source attribution. OCR was unnecessary. The index stores a hash of its approval manifest and checks its chunk bytes, original document IDs, page coverage and citation metadata before enabling the dashboard. Citation links use the immutable Version 2 file and its physical page number.

The dashboard answers two reviewed methodology questions when their exact support is retrieved and presents other queries as cited model output or matching passages. The model sees only retrieved evidence through an explicitly selected loopback client. Model-facing short identifiers resolve to authenticated retrieved chunks and their original pages. A failed or unverifiable response falls back to passages. Citation verification establishes source identity. The reader still checks whether the passage supports the claim.

The [evaluation script](../../scripts/evaluate_scania_rag.py) passed all five expected document/page checks at rank 1 and refused two unsupported questions. The two reviewed answers returned challenge pages 2 and 3, respectively. The installed local `qwen2.5:3b` produced supported answers in two spot checks: landmark selection cited manuscript page 6, and class windows cited challenge page 3. Earlier attempts fell back to passages. This small query set measures behavior in this corpus only. Open-ended answer quality and additional company, visual and OCR corpora remain outside the verified scope.

**Sprint status:** `COMPLETED` for academic SCANIA PDF retrieval, reviewed citations and refusal. Optional open-ended generation remains exploratory.
