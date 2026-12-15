# Isolated OCR runtime

This optional environment is separate from the root project lockfile and the existing \`vision_env\`.

\`\`\`powershell
py -3.11 -m venv rag_env\.venv
.\rag_env\.venv\Scripts\python.exe -m pip install -r rag_env\requirements.txt
\`\`\`

Install the Tesseract OCR executable separately and add it to \`PATH\`. Confirm the requested language packs are installed before running ingestion. The RAG CLI can still ingest TXT/Markdown files without OCR dependencies; PDF and image OCR require this environment.
