"""
image_extractor.py
Extract text (and simple tables) from images using Tesseract OCR.
Supports JPEG, PNG, TIFF, BMP, etc.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from PIL import Image
import pytesseract

logger = logging.getLogger(__name__)

# Minimum confidence (0-100) to include a word in output
_MIN_CONF = 30


def _parse_tsv_to_blocks(tsv: str) -> list[dict[str, Any]]:
    """
    Convert pytesseract TSV output into text-block dicts grouped by line.
    Each returned dict:  {text, bbox, font, size, bold, italic}
    """
    lines_map: dict[tuple, list[dict]] = {}
    for row in tsv.splitlines()[1:]:  # skip header
        parts = row.split("\t")
        if len(parts) < 12:
            continue
        try:
            conf = int(parts[10])
            text = parts[11].strip()
        except (ValueError, IndexError):
            continue
        if conf < _MIN_CONF or not text:
            continue
        try:
            level = int(parts[0])
            block_num = int(parts[2])
            par_num = int(parts[3])
            line_num = int(parts[4])
            x = int(parts[6])
            y = int(parts[7])
            w = int(parts[8])
            h = int(parts[9])
        except ValueError:
            continue
        if level != 5:  # word level only
            continue
        key = (block_num, par_num, line_num)
        lines_map.setdefault(key, []).append(
            {"text": text, "x0": x, "y0": y, "x1": x + w, "y1": y + h}
        )

    blocks: list[dict[str, Any]] = []
    for key in sorted(lines_map.keys()):
        words = sorted(lines_map[key], key=lambda w: w["x0"])
        line_text = " ".join(w["text"] for w in words)
        x0 = words[0]["x0"]
        y0 = words[0]["y0"]
        x1 = words[-1]["x1"]
        y1 = max(w["y1"] for w in words)
        blocks.append(
            {
                "text": line_text,
                "bbox": (x0, y0, x1, y1),
                "font": "",
                "size": 12.0,
                "bold": False,
                "italic": False,
            }
        )
    return blocks


def _detect_tables(text_blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Heuristic: identify rows that look like table rows (multiple
    whitespace-separated columns).  Group consecutive such rows into tables.
    Returns list of table dicts: {rows: [[cell, ...], ...]}
    """
    # A line is a "table row candidate" if it has 2+ tab/multi-space-separated
    # cells that are non-empty.
    row_pattern = re.compile(r"\s{2,}|\t")
    candidate_rows: list[tuple[int, list[str]]] = []
    for idx, block in enumerate(text_blocks):
        cells = [c.strip() for c in row_pattern.split(block["text"]) if c.strip()]
        if len(cells) >= 2:
            candidate_rows.append((idx, cells))

    if not candidate_rows:
        return []

    # Group consecutive candidate rows into tables
    tables: list[dict[str, Any]] = []
    current: list[list[str]] = []
    prev_idx: int | None = None
    for idx, cells in candidate_rows:
        if prev_idx is None or idx == prev_idx + 1:
            current.append(cells)
        else:
            if len(current) >= 2:
                tables.append({"rows": current})
            current = [cells]
        prev_idx = idx
    if len(current) >= 2:
        tables.append({"rows": current})
    return tables


def extract_image_from_pil(
    pil_image: Image.Image,
) -> dict[str, Any]:
    """
    Run OCR on a PIL image and return a page-like dict:
    { "text_blocks": [...], "tables": [...] }
    """
    # Run OCR with TSV output for position data
    try:
        tsv = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.STRING)
    except pytesseract.TesseractNotFoundError:
        logger.error("Tesseract is not installed or not on PATH")
        return {"text_blocks": [], "tables": []}

    text_blocks = _parse_tsv_to_blocks(tsv)
    tables = _detect_tables(text_blocks)
    return {"text_blocks": text_blocks, "tables": tables}


def extract_image(image_path: str | Path) -> dict[str, Any]:
    """
    Extract text content from an image file (JPEG, PNG, TIFF, …).

    Returns a document dict with a single page:
    { "pages": [ { "page_num": 1, "text_blocks": [...], "tables": [...] } ] }
    """
    image_path = Path(image_path)
    with Image.open(str(image_path)) as img:
        # Convert to RGB to handle palette / RGBA images
        img = img.convert("RGB")
        page_data = extract_image_from_pil(img)

    return {
        "pages": [
            {
                "page_num": 1,
                "text_blocks": page_data["text_blocks"],
                "tables": page_data["tables"],
            }
        ]
    }
