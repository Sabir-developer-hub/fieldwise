"""Make a clean invoice page look scanned or photographed, reproducibly.

    scan   grayscale at 150 dpi, slightly skewed, blurred and speckled, JPEG-compressed,
           saved as an image-only PDF with no text layer (what an office scanner produces)
    photo  colour, on a desk background, in perspective, with uneven light and a warm paper
           tint, saved as a JPEG (a phone photo); multi-page invoices become a PDF of photos

The answer key does not change: the same invoice, harder to read. Every effect is drawn
from a seeded random generator, so the same seed gives the same images.
"""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

LOOKS = ("pdf", "scan", "photo")
SCAN_DPI = 150
PHOTO_DPI = 130


def _np():
    import numpy as np

    return np


def _noise(img: Any, sigma: float, r: random.Random) -> Any:
    from PIL import Image

    np = _np()
    a = np.asarray(img).astype(np.float32)
    a += np.random.default_rng(r.randrange(2**32)).normal(0, sigma, a.shape)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


def _jpeg(img: Any, quality: int) -> Any:
    import io

    from PIL import Image

    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).convert(img.mode)


def scan(page: Any, r: random.Random) -> Any:
    from PIL import Image, ImageFilter

    g = page.convert("L")
    g = g.rotate(r.uniform(-1.5, 1.5), resample=Image.BICUBIC, expand=False, fillcolor=255)
    g = g.filter(ImageFilter.GaussianBlur(r.uniform(0.3, 0.7)))
    g = g.point(lambda v: min(255, int(v * 0.92 + 18)))  # greyish paper, weaker black
    g = _noise(g, r.uniform(6, 12), r)
    np = _np()
    a = np.asarray(g).copy()  # a few dark specks, as from dust on the glass
    rng = np.random.default_rng(r.randrange(2**32))
    n = r.randint(40, 160)
    a[rng.integers(0, a.shape[0], n), rng.integers(0, a.shape[1], n)] = 40
    return _jpeg(Image.fromarray(a), r.randint(45, 70))


def _perspective_coeffs(src: list[tuple[float, float]], dst: list[tuple[float, float]]):
    """Coefficients for PIL's PERSPECTIVE transform, mapping output points to input points."""
    np = _np()
    rows = []
    for (x, y), (u, v) in zip(dst, src, strict=True):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    b = np.array([c for pt in src for c in pt], dtype=float)
    return np.linalg.solve(np.array(rows, dtype=float), b).tolist()


def photo(page: Any, r: random.Random) -> Any:
    from PIL import Image, ImageFilter

    np = _np()
    w, h = page.size
    a = np.asarray(page.convert("RGB")).astype(np.float32)
    a *= np.array([1.0, r.uniform(0.95, 0.98), r.uniform(0.86, 0.92)])  # warm paper
    # uneven light: brighter on one side, falling off to the other
    angle = r.uniform(0, 2 * np.pi)
    yy, xx = np.mgrid[0:h, 0:w]
    t = (np.cos(angle) * xx / w + np.sin(angle) * yy / h)
    t = (t - t.min()) / max(t.max() - t.min(), 1e-6)
    a *= (1.0 - r.uniform(0.15, 0.3) * t)[..., None]
    paper = Image.fromarray(a.clip(0, 255).astype(np.uint8))

    # on a desk, in perspective: the page corners land somewhere inside a bigger canvas
    m = int(0.07 * max(w, h))
    cw, ch = w + 2 * m, h + 2 * m
    desk = tuple(r.randint(60, 120) for _ in range(3))
    j = 0.03 * min(w, h)

    def jit(x: float, y: float) -> tuple[float, float]:
        return (x + r.uniform(-j, j), y + r.uniform(-j, j))

    dst = [jit(m, m), jit(m + w, m), jit(m + w, m + h), jit(m, m + h)]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    coeffs = _perspective_coeffs(src, dst)
    warped = paper.transform((cw, ch), Image.PERSPECTIVE, coeffs, Image.BICUBIC,
                             fillcolor=desk)
    warped = warped.rotate(r.uniform(-2.5, 2.5), resample=Image.BICUBIC, fillcolor=desk)
    warped = warped.filter(ImageFilter.GaussianBlur(r.uniform(0.5, 1.0)))
    warped = _noise(warped, r.uniform(4, 8), r)
    return _jpeg(warped, r.randint(60, 80))


def write(pdf: Path, look: str, seed: int) -> Path:
    """Replace a clean invoice PDF with its scanned or photographed version; the new path."""
    from fieldwise.images import render_pdf

    r = random.Random(seed)
    dpi = SCAN_DPI if look == "scan" else PHOTO_DPI
    pages = [(scan if look == "scan" else photo)(p, r) for p in render_pdf(pdf, dpi)]
    pdf.unlink()
    if look == "photo" and len(pages) == 1:
        out = pdf.with_suffix(".jpg")
        pages[0].save(out, "JPEG", quality=90)
    else:  # an image-only PDF: no text layer at all
        out = pdf
        pages[0].save(out, "PDF", resolution=dpi, save_all=True, append_images=pages[1:])
    return out
