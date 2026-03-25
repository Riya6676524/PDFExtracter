"""
pdf_extractor.py
Extract text blocks and tables from text-based PDFs using pdfplumber.
Falls back to OCR extraction (via image_extractor) when a page has no
selectable text (i.e. scanned / image-only pages).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pdfplumber
import fitz  # PyMuPDF – used for rendering scanned pages to images

from .image_extractor import extract_image_from_pil

logger = logging.getLogger(__name__)


def _is_scanned_page(page: pdfplumber.page.Page) -> bool:
    """Return True when a pdfplumber page carries no extractable text."""
    text = page.extract_text() or ""
    return len(text.strip()) == 0


def _extract_text_blocks(page: pdfplumber.page.Page) -> list[dict[str, Any]]:
    """Return a list of text-block dicts for one pdfplumber page."""
    blocks: list[dict[str, Any]] = []
    chars = page.chars
    if not chars:
        return blocks

    # Group characters into lines by their top-y coordinate (±2 pt tolerance)
    lines: dict[float, list[dict]] = {}
    for ch in chars:
        key = round(ch["top"] / 2) * 2
        lines.setdefault(key, []).append(ch)

    for _, line_chars in sorted(lines.items()):
        line_chars.sort(key=lambda c: c["x0"])
        text = "".join(c["text"] for c in line_chars)
        if not text.strip():
            continue
        first = line_chars[0]
        blocks.append(
            {
                "text": text,
                "bbox": (
                    first["x0"],
                    first["top"],
                    line_chars[-1]["x1"],
                    first["bottom"],
                ),
                "font": first.get("fontname", ""),
                "size": first.get("size", 12.0),
                "bold": "Bold" in first.get("fontname", ""),
                "italic": "Italic" in first.get("fontname", "")
                or "Oblique" in first.get("fontname", ""),
            }
        )
    return blocks


def _extract_tables(page: pdfplumber.page.Page) -> list[dict[str, Any]]:
    """Return a list of table dicts for one pdfplumber page."""
    tables: list[dict[str, Any]] = []
    for tbl in page.extract_tables():
        # Normalise: replace None with empty string
        rows = [
            [cell if cell is not None else "" for cell in row] for row in tbl
        ]
        if rows:
            tables.append({"rows": rows})
    return tables


def extract_pdf(pdf_path: str | Path) -> dict[str, Any]:
    """
    Extract content from a PDF file.

    Returns a document dict:
    {
        "pages": [
            {
                "page_num": int,          # 1-based
                "text_blocks": [...],
                "tables": [...],
            },
            ...
        ]
    }
    """
    pdf_path = Path(pdf_path)
    pages_data: list[dict[str, Any]] = []

    # Open with PyMuPDF as well for rendering scanned pages
    fitz_doc = fitz.open(str(pdf_path))

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            if _is_scanned_page(page):
                logger.info("Page %d looks scanned – using OCR", page_num)
                # Render to PIL image at 200 dpi and run OCR
                fitz_page = fitz_doc[page_num - 1]
                mat = fitz.Matrix(200 / 72, 200 / 72)
                pix = fitz_page.get_pixmap(matrix=mat, alpha=False)
                from PIL import Image
                import io

                img_data = pix.tobytes("png")
                pil_img = Image.open(io.BytesIO(img_data))
                ocr_result = extract_image_from_pil(pil_img)
                pages_data.append(
                    {
                        "page_num": page_num,
                        "text_blocks": ocr_result["text_blocks"],
                        "tables": ocr_result["tables"],
                    }
                )
            else:
                text_blocks = _extract_text_blocks(page)
                tables = _extract_tables(page)
                pages_data.append(
                    {
                        "page_num": page_num,
                        "text_blocks": text_blocks,
                        "tables": tables,
                    }
                )

    fitz_doc.close()
    return {"pages": pages_data}
