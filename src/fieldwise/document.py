"""Load a document: page texts, and page images for the vision routes.

Routes decide what the model sees:

    text    the PDF's own text layer (digital PDFs, .txt, .md)
    ocr     text read from the page images by local OCR
    vision  the page images themselves
    hybrid  the page images plus their OCR text
    auto    text when the PDF has a text layer, otherwise vision

In every image route the OCR text is also what quotes are checked against, so a vision
model's evidence is still verified against the page.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from fieldwise.images import IMAGE_SUFFIXES, ImageError, PageImage, encode, ocr, page_images

TEXT_SUFFIXES = {".txt", ".md"}
ROUTES = ("auto", "text", "ocr", "vision", "hybrid")
IMAGE_ROUTES = ("ocr", "vision", "hybrid")
SCANNED_DEFAULT = "vision"  # what auto picks for scans and photos (see the README's results)


class DocumentError(ValueError):
    pass


@dataclass
class Document:
    name: str
    pages: list[str]  # the text quotes are checked against (text layer or OCR)
    images: list[PageImage] = field(default_factory=list)  # sent to the model if present
    route: str = "text"

    @property
    def ocr(self) -> bool:
        """The page text came from OCR, so it may contain recognition errors."""
        return self.route in IMAGE_ROUTES

    @property
    def show_text(self) -> bool:
        return self.route != "vision"

    def render(self) -> str:
        """The text the model sees, with page markers it can cite."""
        return "\n\n".join(f"=== page {i} ===\n{text.strip()}"
                           for i, text in enumerate(self.pages, 1))


def load_document(path: str | Path, route: str = "auto") -> Document:
    p = Path(path)
    if route not in ROUTES:
        raise DocumentError(f"unknown route {route!r}: choose one of {', '.join(ROUTES)}")
    if not p.is_file():
        raise DocumentError(f"not a file: {p}")
    suffix = p.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        if route in IMAGE_ROUTES:
            raise DocumentError(f"{p.name} is a text file: route {route!r} needs a PDF or image")
        return _text_doc(p, p.read_text(encoding="utf-8-sig").split("\f"))  # \f = page break
    if suffix not in IMAGE_SUFFIXES and suffix != ".pdf":
        raise DocumentError(f"unsupported file type {suffix or '(none)'}: use .pdf, an image "
                            "(.png, .jpg, .tif, .webp), .txt or .md")

    text_layer = _pdf_pages(p) if suffix == ".pdf" else []
    has_text = any(t.strip() for t in text_layer)
    if route == "text" or (route == "auto" and has_text):
        if not has_text:
            raise DocumentError(f"{p.name} has no text layer (a scan or photo?): use "
                                "--route ocr, vision or hybrid, or leave it on auto")
        return Document(p.name, text_layer)
    return image_document(p, SCANNED_DEFAULT if route == "auto" else route)


def image_document(p: Path, route: str) -> Document:
    try:
        imgs = page_images(p)
        pages = [ocr(img) for img in imgs]
        sent = [encode(img) for img in imgs] if route != "ocr" else []
    except ImageError as e:
        raise DocumentError(str(e)) from e
    except Exception as e:
        raise DocumentError(f"could not read {p.name} as images: {e}") from e
    if route == "ocr" and not any(t.strip() for t in pages):
        raise DocumentError(f"OCR found no text in {p.name}")
    return Document(p.name, pages, sent, route)


def _text_doc(p: Path, pages: list[str]) -> Document:
    if not any(t.strip() for t in pages):
        raise DocumentError(f"{p.name} is empty")
    return Document(p.name, pages)


def _pdf_pages(p: Path) -> list[str]:
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover - pypdf is a core dependency
        raise DocumentError("reading PDFs needs pypdf: pip install pypdf") from e
    try:
        reader = PdfReader(str(p))
        return [page.extract_text() or "" for page in reader.pages]
    except Exception as e:
        raise DocumentError(f"could not read {p.name}: {e}") from e
