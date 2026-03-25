"""
excel_converter.py
Convert an extracted document dict into an .xlsx Excel file.
"""

from __future__ import annotations

import io
import logging
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)

_HEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
_THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)


def _write_text_blocks(ws, text_blocks: list[dict[str, Any]], start_row: int) -> int:
    """Write text blocks to the worksheet. Returns the next available row."""
    row = start_row
    for block in text_blocks:
        text = block.get("text", "").strip()
        if not text:
            continue
        cell = ws.cell(row=row, column=1, value=text)
        cell.font = Font(
            bold=block.get("bold", False),
            italic=block.get("italic", False),
            size=min(block.get("size", 12.0), 14),  # cap font size for Excel
        )
        cell.alignment = Alignment(wrap_text=True)
        row += 1
    return row


def _write_table(ws, table_data: dict[str, Any], start_row: int) -> int:
    """Write a table to the worksheet. Returns the next available row."""
    rows = table_data.get("rows", [])
    if not rows:
        return start_row

    col_count = max(len(r) for r in rows)
    row = start_row
    for r_idx, data_row in enumerate(rows):
        is_header = r_idx == 0
        for c_idx, cell_value in enumerate(data_row):
            col = c_idx + 1
            cell = ws.cell(row=row, column=col, value=str(cell_value) if cell_value else "")
            cell.border = _THIN_BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if is_header:
                cell.font = Font(bold=True)
                cell.fill = _HEADER_FILL
        row += 1

    # Auto-size columns (approximate)
    for col_idx in range(1, col_count + 1):
        max_len = 0
        col_letter = get_column_letter(col_idx)
        for r in range(start_row, row):
            val = ws.cell(row=r, column=col_idx).value or ""
            max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 60)

    return row + 1  # blank row after table


def to_excel(document: dict[str, Any]) -> bytes:
    """
    Convert a document dict (produced by pdf_extractor or image_extractor)
    into an .xlsx file and return its raw bytes.

    Each page becomes a separate worksheet.
    """
    wb = Workbook()
    wb.remove(wb.active)  # remove default empty sheet

    pages = document.get("pages", [])
    for page in pages:
        page_num = page.get("page_num", 1)
        ws = wb.create_sheet(title=f"Page {page_num}")

        text_blocks = page.get("text_blocks", [])
        tables = page.get("tables", [])

        # Interleave by vertical position (y0 coordinate)
        items: list[tuple[float, str, Any]] = []
        for block in text_blocks:
            y0 = block.get("bbox", (0, 0, 0, 0))[1] if block.get("bbox") else 0
            items.append((y0, "text", block))
        for tbl in tables:
            items.append((float("inf"), "table", tbl))
        items.sort(key=lambda x: x[0])

        current_row = 1
        for _, kind, data in items:
            if kind == "text":
                current_row = _write_text_blocks(ws, [data], current_row)
            else:
                current_row = _write_table(ws, data, current_row)

    # Ensure at least one sheet
    if not wb.sheetnames:
        wb.create_sheet(title="Sheet1")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
