# Isolated OCR runtime

This optional environment is separate from the root project lockfile and the existing `vision_env`.

```powershell
py -3.11 -m venv rag_env\.venv
.\rag_env\.venv\Scripts\python.exe -m pip install -r rag_env\requirements.txt
```

The application uses this environment to read imported PDFs. For scanned pages it uses Tesseract when it is installed, otherwise the text recognition built into Windows (`src/rag/windows_ocr.ps1`). On another system without Tesseract, native text still works and a scanned document is refused with an explanation. A PDF may hold 300 pages, 40 of them scanned. Nothing leaves the computer.

To use Tesseract, install its executable separately and add it to `PATH`. Confirm the requested language packs are installed. The RAG CLI can still ingest TXT/Markdown files without OCR dependencies; PDF and image OCR require this environment.
