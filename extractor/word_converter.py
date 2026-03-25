"""
word_converter.py
Convert an extracted document dict into a .docx Word file.
"""

from __future__ import annotations

import io
import logging
from typing import Any

from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.enum.text import WD_ALIGN_PARAGRAPH

logger = logging.getLogger(__name__)

# Paragraph styles exposed by default in Word
_HEADING_SIZE_THRESHOLD = 14.0  # pts – text larger than this becomes Heading 2


def _set_cell_border(cell, border_size: int = 4) -> None:
    """Apply a simple border to a table cell (used to mirror table lines)."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    for side in ("top", "left", "bottom", "right"):
        tag = OxmlElement(f"w:{side}")
        tag.set(qn("w:val"), "single")
        tag.set(qn("w:sz"), str(border_size))
        tag.set(qn("w:color"), "000000")
        tcPr.append(tag)


def _add_text_block(doc: Document, block: dict[str, Any]) -> None:
    """Add a text block as a paragraph to the document."""
    text = block.get("text", "")
    if not text.strip():
        return

    size = block.get("size", 12.0)
    bold = block.get("bold", False)
    italic = block.get("italic", False)

    if size >= _HEADING_SIZE_THRESHOLD:
        para = doc.add_heading(level=2)
        para.clear()
    else:
        para = doc.add_paragraph()

    run = para.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)


def _add_table(doc: Document, table_data: dict[str, Any]) -> None:
    """Add a table to the document."""
    rows = table_data.get("rows", [])
    if not rows:
        return

    col_count = max(len(r) for r in rows)
    tbl = doc.add_table(rows=len(rows), cols=col_count)
    tbl.style = "Table Grid"

    for r_idx, row in enumerate(rows):
        for c_idx, cell_text in enumerate(row):
            if c_idx >= col_count:
                break
            cell = tbl.cell(r_idx, c_idx)
            cell.text = str(cell_text) if cell_text is not None else ""
            # Bold first row (header assumption)
            if r_idx == 0:
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.bold = True
            _set_cell_border(cell)

    doc.add_paragraph()  # spacing after table


def to_word(document: dict[str, Any]) -> bytes:
    """
    Convert a document dict (produced by pdf_extractor or image_extractor)
    into a .docx file and return its raw bytes.
    """
    doc = Document()

    # Use narrow margins for better fidelity
    for section in doc.sections:
        section.top_margin = Pt(36)
        section.bottom_margin = Pt(36)
        section.left_margin = Pt(54)
        section.right_margin = Pt(54)

    pages = document.get("pages", [])
    for page in pages:
        page_num = page.get("page_num", 1)
        if len(pages) > 1:
            doc.add_heading(f"Page {page_num}", level=1)

        text_blocks = page.get("text_blocks", [])
        tables = page.get("tables", [])

        # Interleave text and tables in vertical order using bbox.y0 when available
        items: list[tuple[float, str, Any]] = []
        for block in text_blocks:
            y0 = block.get("bbox", (0, 0, 0, 0))[1] if block.get("bbox") else 0
            items.append((y0, "text", block))
        for tbl in tables:
            # Tables don't have a reliable y0 – place them after the last text
            items.append((float("inf"), "table", tbl))

        items.sort(key=lambda x: x[0])

        for _, kind, data in items:
            if kind == "text":
                _add_text_block(doc, data)
            else:
                _add_table(doc, data)

        # Page break between pages (but not after the last page)
        if page_num < len(pages):
            doc.add_page_break()

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
