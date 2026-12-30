"""Read one local PDF or picture, page by page. Runs in rag_env, which has the PDF and picture libraries.

    rag_env/.venv/Scripts/python.exe -m src.rag.extract <file> [language]

Text already in the PDF is used as it is. A page without text goes through text recognition: Tesseract
when it is installed, otherwise the engine built into Windows. The result is JSON on standard output.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

MAXIMUM_PAGES, MAXIMUM_OCR_PAGES, MAXIMUM_PIXELS, MINIMUM_CHARACTERS = 300, 40, 50_000_000, 40
WINDOWS_LANGUAGES = {"fra": "fr-FR", "eng": "en-US", "ara": "ar-SA"}


def _tesseract(images, language):
    from .ingest import _ocr_image_bytes

    pages = []
    for path in images:
        blocks = _ocr_image_bytes(path.read_bytes(), language=language)
        confidence = sum(block["ocr_confidence"] for block in blocks) / len(blocks) if blocks else None
        pages.append(("\n".join(block["text"] for block in blocks), confidence))
    return pages


def _windows(images, language):
    """The Windows engine gives no confidence, so none is reported."""
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "text.json"
        script = Path(__file__).with_name("windows_ocr.ps1")
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        done = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(script),
                               WINDOWS_LANGUAGES[language], str(output), *map(str, images)], capture_output=True, timeout=150)
        if done.returncode or not output.exists():
            raise RuntimeError("La reconnaissance de texte de Windows a échoué.")
        return [("\n".join(page["lines"] or []), None) for page in json.loads(output.read_text(encoding="utf-8"))["pages"]]


def recognise(images, language):
    if not images:
        return None, []
    if shutil.which("tesseract"):
        return "TESSERACT", _tesseract(images, language)
    if os.name == "nt":
        return "WINDOWS_OCR", _windows(images, language)
    raise RuntimeError("Ce document est une image. Installez Tesseract pour en lire le texte.")


def _picture(path, folder):
    from PIL import Image

    with Image.open(path) as image:
        if image.width * image.height > MAXIMUM_PIXELS or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Cette image est trop grande ou animée.")
        image = image.convert("RGB")
        image.thumbnail((4000, 4000))
        copy = folder / "0.png"
        image.save(copy)
    return copy


def read(path, language="fra"):
    path = Path(path)
    if language not in WINDOWS_LANGUAGES:
        raise ValueError("Langue inconnue.")
    pages, scans = {}, {}
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary).resolve()
        if path.suffix.lower() == ".pdf":
            import pymupdf

            try:
                with pymupdf.open(path) as pdf:
                    if pdf.needs_pass:
                        raise ValueError("Ce PDF est protégé par un mot de passe.")
                    if not 1 <= len(pdf) <= MAXIMUM_PAGES:
                        raise ValueError(f"Un PDF doit avoir de 1 à {MAXIMUM_PAGES} pages.")
                    for number, page in enumerate(pdf, start=1):
                        text = unicodedata.normalize("NFC", page.get_text("text")).replace("\u00ad", "").strip()
                        pages[number] = text, "PDF_TEXT", None
                        # A page with a few words and a picture is probably a scan with a stamp or a page number.
                        if len(text) < MINIMUM_CHARACTERS and page.get_images():
                            if len(scans) == MAXIMUM_OCR_PAGES:
                                raise ValueError(f"Ce PDF a plus de {MAXIMUM_OCR_PAGES} pages numérisées. Découpez-le.")
                            scans[number] = folder / f"{number}.png"
                            page.get_pixmap(dpi=200, alpha=False).save(scans[number])
            except ValueError:
                raise
            except Exception:  # The library names the file with its full path, in English.
                raise ValueError("Ce PDF n'a pas pu être lu. Il est peut-être abîmé.") from None
        else:
            scans[1] = _picture(path, folder)
        engine, texts = recognise(list(scans.values()), language)
        for number, (text, confidence) in zip(scans, texts, strict=True):
            pages[number] = unicodedata.normalize("NFC", text).strip(), engine, confidence
    return {"page_count": len(pages), "ocr_engine": engine, "pages": [
        {"page": number, "text": text, "method": method, "confidence": confidence}
        for number, (text, method, confidence) in sorted(pages.items()) if text]}


def main():
    try:
        result = read(*sys.argv[1:3])
    except (ValueError, RuntimeError) as exc:
        result = {"error": str(exc)}
    sys.stdout.buffer.write(json.dumps(result).encode())


if __name__ == "__main__":
    main()
