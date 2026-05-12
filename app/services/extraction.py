from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


MIN_TEXT_CHARS = 80


class ExtractionError(RuntimeError):
    pass


def extract_text_from_upload(content: bytes, filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".txt", ".text"}:
        return _decode_text(content)
    if suffix == ".pdf" or content.startswith(b"%PDF"):
        return _extract_pdf_text(content)
    return _decode_text(content)


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return content.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    raise ExtractionError("Could not decode uploaded file as text.")


def _extract_pdf_text(content: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(content)
        tmp.flush()

        candidates = [
            _extract_with_pdfplumber(tmp.name),
            _extract_with_pdftotext(tmp.name),
        ]
        text = max(candidates, key=len).strip()
        if len(text) >= MIN_TEXT_CHARS:
            return text

        ocr_text = _extract_with_tesseract(tmp.name).strip()
        if ocr_text:
            return ocr_text
        if text:
            return text

    raise ExtractionError("Could not extract text from the PDF.")


def _extract_with_pdfplumber(path: str) -> str:
    try:
        import pdfplumber
    except ImportError:
        return ""

    try:
        pages: list[str] = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                pages.append(page.extract_text(x_tolerance=1, y_tolerance=3) or "")
        return "\n\n".join(pages)
    except Exception:
        return ""


def _extract_with_pdftotext(path: str) -> str:
    try:
        completed = subprocess.run(
            ["pdftotext", path, "-"],
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout


def _extract_with_tesseract(path: str) -> str:
    try:
        from pdf2image import convert_from_path
        import pytesseract
    except ImportError:
        return ""

    try:
        images = convert_from_path(path, dpi=200)
    except Exception:
        return ""

    pages: list[str] = []
    for image in images:
        try:
            pages.append(pytesseract.image_to_string(image))
        except Exception:
            continue
    return "\n\n".join(pages)

