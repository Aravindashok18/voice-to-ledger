"""Extracts text from an uploaded invoice.

Digital PDFs (produced by accounting software, not scanned) contain a real
text layer, so pdfminer.six lifts it directly with no OCR needed. Scanned
invoices and photographed receipts have no text layer, so a page rendered
at 300 dpi is run through Tesseract instead. A digital PDF that yields
almost no extractable text is treated as a scan and retried via OCR.
"""
from pathlib import Path

from pdfminer.high_level import extract_text as pdfminer_extract_text

_MIN_DIGITAL_TEXT_CHARS = 20
_OCR_DPI = 300


class OcrDependencyError(RuntimeError):
    """Raised when Tesseract/Poppler aren't installed on this machine."""


def _is_pdf(path: Path) -> bool:
    return path.suffix.lower() == ".pdf"


def _ocr_pdf(path: Path) -> str:
    try:
        from pdf2image import convert_from_path
        import pytesseract
    except ImportError as exc:  # pragma: no cover - import guard
        raise OcrDependencyError(str(exc)) from exc

    try:
        pages = convert_from_path(str(path), dpi=_OCR_DPI)
    except Exception as exc:
        raise OcrDependencyError(
            f"Could not rasterize PDF for OCR (is Poppler installed?): {exc}"
        ) from exc

    try:
        return "\n".join(pytesseract.image_to_string(page) for page in pages)
    except Exception as exc:
        raise OcrDependencyError(
            f"Tesseract OCR failed (is the tesseract binary installed?): {exc}"
        ) from exc


def _ocr_image(path: Path) -> str:
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - import guard
        raise OcrDependencyError(str(exc)) from exc

    try:
        with Image.open(path) as img:
            return pytesseract.image_to_string(img)
    except Exception as exc:
        raise OcrDependencyError(
            f"Tesseract OCR failed (is the tesseract binary installed?): {exc}"
        ) from exc


def extract_invoice_text(path: str) -> str:
    file_path = Path(path)

    if _is_pdf(file_path):
        digital_text = (pdfminer_extract_text(str(file_path)) or "").strip()
        if len(digital_text) >= _MIN_DIGITAL_TEXT_CHARS:
            return digital_text
        return _ocr_pdf(file_path).strip()

    return _ocr_image(file_path).strip()
