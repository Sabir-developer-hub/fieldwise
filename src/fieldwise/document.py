"""Load a document as a list of page texts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

TEXT_SUFFIXES = {".txt", ".md"}


class DocumentError(ValueError):
    pass


@dataclass
class Document:
    name: str
    pages: list[str]

    def render(self) -> str:
        """The text the model sees, with page markers it can cite."""
        return "\n\n".join(f"=== page {i} ===\n{text.strip()}"
                           for i, text in enumerate(self.pages, 1))


def load_document(path: str | Path) -> Document:
    p = Path(path)
    if not p.is_file():
        raise DocumentError(f"not a file: {p}")
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        pages = _pdf_pages(p)
    elif suffix in TEXT_SUFFIXES:
        pages = p.read_text(encoding="utf-8-sig").split("\f")  # form feed = page break
    else:
        raise DocumentError(f"unsupported file type {suffix or '(none)'}: use .pdf, .txt or .md")
    if not any(t.strip() for t in pages):
        raise DocumentError(
            f"{p.name} has no text layer (a scan or photo?). Scanned documents are not "
            "supported yet; they are planned with OCR and vision models.")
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
