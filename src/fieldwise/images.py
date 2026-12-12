"""Page images and OCR, for scans and photos.

Everything here is local and free: pypdfium2 renders PDF pages, Pillow reads photos, and
RapidOCR (ONNX models bundled with the package) turns pages into text. Install with
`pip install "fieldwise[scans]"`.

OCR text is used two ways: as the document text in the `ocr` and `hybrid` routes, and as
the text that quotes are checked against in every image route. OCR makes mistakes ("£"
read as "f", missing spaces), so quotes are matched to it approximately (see grounding.py).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"}
RENDER_DPI = 200
MAX_SIDE = 2000  # longest side sent to a vision model, in pixels
INSTALL = 'scans and photos need extra packages: pip install "fieldwise[scans]"'


class ImageError(ValueError):
    pass


@dataclass
class PageImage:
    data: bytes
    mime: str


def _pil():
    try:
        from PIL import Image
    except ImportError as e:
        raise ImageError(INSTALL) from e
    return Image


def render_pdf(path: str | Path, dpi: int = RENDER_DPI) -> list[Any]:
    """Every page of a PDF as a PIL image."""
    try:
        import pypdfium2 as pdfium
    except ImportError as e:
        raise ImageError(INSTALL) from e
    pdf = pdfium.PdfDocument(str(path))
    try:
        return [pdf[i].render(scale=dpi / 72).to_pil().convert("RGB") for i in range(len(pdf))]
    finally:
        pdf.close()


def open_image(path: str | Path) -> list[Any]:
    """Every frame of an image file (a multi-page TIFF has several) as PIL images."""
    Image = _pil()
    try:
        img = Image.open(path)
    except Exception as e:
        raise ImageError(f"could not read {Path(path).name}: {e}") from e
    frames = []
    for i in range(getattr(img, "n_frames", 1)):
        img.seek(i)
        frames.append(_upright(img.copy()).convert("RGB"))
    return frames


def _upright(img: Any) -> Any:
    """Apply a photo's EXIF orientation, as phones store portrait shots sideways."""
    from PIL import ImageOps

    return ImageOps.exif_transpose(img) or img


def page_images(path: str | Path) -> list[Any]:
    p = Path(path)
    return render_pdf(p) if p.suffix.lower() == ".pdf" else open_image(p)


def encode(img: Any, max_side: int = MAX_SIDE) -> PageImage:
    """A page as JPEG bytes for a vision model, scaled down if it is very large."""
    scale = max_side / max(img.size)
    if scale < 1:
        img = img.resize((round(img.width * scale), round(img.height * scale)))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=90)
    return PageImage(buf.getvalue(), "image/jpeg")


# --- OCR -------------------------------------------------------------------------------

_engine = None


def _ocr_engine():
    global _engine
    if _engine is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as e:
            raise ImageError(INSTALL) from e
        _engine = RapidOCR()
    return _engine


def ocr(img: Any) -> str:
    """The text of one page image, as lines in reading order."""
    import numpy as np

    result, _ = _ocr_engine()(np.array(img.convert("RGB")))
    return lines_from_boxes([(box, text) for box, text, _score in result or []])


def lines_from_boxes(boxes: list[tuple[list[list[float]], str]]) -> str:
    """Group OCR word boxes into text lines: top to bottom, then left to right.

    Boxes whose vertical centres are closer than half a line height share a line. A wide
    horizontal gap becomes two spaces, which keeps table columns apart for the model.
    """
    items = []
    for box, text in boxes:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), max(xs), text))
    if not items:
        return ""
    items.sort()
    heights = sorted(h for _, h, _, _, _ in items)
    tol = max(heights[len(heights) // 2], 1) / 2
    rows: list[list[tuple]] = []
    for it in items:
        if rows and abs(it[0] - _centre(rows[-1])) <= tol:
            rows[-1].append(it)
        else:
            rows.append([it])
    out = []
    for row in rows:
        row.sort(key=lambda it: it[2])
        line = row[0][4]
        for i in range(1, len(row)):
            gap = row[i][2] - row[i - 1][3]
            line += ("  " if gap > 4 * tol else " ") + row[i][4]  # wider than 2 line heights
        out.append(line)
    return "\n".join(out)


def _centre(row: list[tuple]) -> float:
    return sum(it[0] for it in row) / len(row)
