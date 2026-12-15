# Sprint 2 — Document collection and multimodal RAG protocol

## Official workflow alignment

This implementation supports the approved \`System Functional Workflow\` block **Technical & Company Documents → Multimodal RAG (OCR + LLM)**. It does not replace or simplify the architecture. The retrieval output is intended to provide technical guidance, repair/replacement evidence and company information only when authentic, authorized source documents are supplied.

## Evidence lifecycle

1. A document owner supplies a local PDF, text file, Markdown file or image.
2. The owner records the document in a local \`rag-source-manifest.json\` with source reference, owner, version, license, written rights evidence and confidentiality.
3. The ingestion gate rejects unapproved rights, unknown licenses, path traversal, unsupported formats and oversized files.
4. PDF pages use native text extraction where available. Scanned PDF pages and images use Tesseract OCR.
5. Each chunk preserves document SHA-256, title, source reference, version, license, rights evidence, page, OCR region and OCR confidence.
6. Local BM25 + sparse TF-IDF lexical retrieval ranks evidence. These are not dense semantic embeddings.
7. A configured local OpenAI-compatible LLM receives only the retrieved evidence and the question.
8. The answer must return exact retrieved chunk IDs. Unknown or missing citations are rejected; insufficient evidence results in abstention.
9. Every answer remains marked for human review.

## Privacy boundary

The default LLM client accepts loopback endpoints only. A remote endpoint requires explicit configuration and \`RAG_ALLOW_REMOTE_LLM=1\`. The pipeline additionally checks that every retrieved document is \`PUBLIC\` and explicitly allows remote processing. \`INTERNAL\` and \`CONFIDENTIAL\` sources are never sent remotely.

The local index stores extracted text and provenance under the Git-ignored \`data/processed/rag/\` path. Original documents are not copied or committed.

## Image and CLIP boundary

OCR of an approved local image is supported. This does not mean that the existing Vision CLIP model is approved for RAG retrieval. The current visual package is \`TECHNICAL_DEMO_ONLY\`; its evidence contract disables RAG indexing and transmission and carries unverified rights. The adapter rejects that contract. Dense visual retrieval must wait for a rights-cleared image corpus, a validated embedding/index contract and an explicit project approval.

## Acceptance criteria

- [x] Rights-gated local source manifest.
- [x] PDF text extraction and OCR fallback code.
- [x] Image OCR code with page/region/confidence metadata.
- [x] Deterministic evidence chunking.
- [x] BM25 + sparse TF-IDF retrieval.
- [x] Local-only LLM adapter by default.
- [x] Citation validation and insufficient-evidence abstention.
- [x] Software tests using temporary text fixtures only.
- [ ] Real approved technical/company documents supplied.
- [ ] Tesseract and language packs installed and version recorded on the owner machine.
- [ ] Actual OCR quality reviewed against source pages.
- [ ] Local LLM selected, installed and tested.
- [ ] Retrieval relevance evaluated by a human-reviewed query set.
- [ ] Dense text and visual embeddings approved and integrated.
- [ ] End-to-end RAG acceptance on real approved corpus.

**Sprint status:** \`PARTIAL\`. The software baseline is testable, but corpus collection, OCR quality review, LLM execution and multimodal semantic retrieval remain pending. No real RAG answer or accuracy metric is claimed.
