"""
tests/test_extractors.py
Unit tests for extractor package (no real PDF/image files needed).
"""

import io
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

# ---------------------------------------------------------------------------
# Stub out pytesseract so tests run without Tesseract being on PATH in CI
# ---------------------------------------------------------------------------
_fake_tess = types.ModuleType("pytesseract")
_fake_tess.Output = types.SimpleNamespace(STRING="string")
_fake_tess.TesseractNotFoundError = Exception

SAMPLE_TSV = "\t".join(
    ["level", "page_num", "block_num", "par_num", "line_num",
     "word_num", "left", "top", "width", "height", "conf", "text"]
) + "\n" + "\t".join(
    ["5", "1", "1", "1", "1", "1", "10", "20", "50", "15", "90", "Hello"]
) + "\n" + "\t".join(
    ["5", "1", "1", "1", "1", "2", "70", "20", "50", "15", "85", "World"]
)

_fake_tess.image_to_data = MagicMock(return_value=SAMPLE_TSV)
sys.modules["pytesseract"] = _fake_tess


# ---------------------------------------------------------------------------
# Now import the modules under test
# ---------------------------------------------------------------------------
from extractor.image_extractor import (  # noqa: E402
    _detect_tables,
    _parse_tsv_to_blocks,
    extract_image_from_pil,
)
from extractor.word_converter import to_word  # noqa: E402
from extractor.excel_converter import to_excel  # noqa: E402


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestParseTsvToBlocks(unittest.TestCase):
    def test_basic_line(self):
        blocks = _parse_tsv_to_blocks(SAMPLE_TSV)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["text"], "Hello World")

    def test_bbox_set(self):
        blocks = _parse_tsv_to_blocks(SAMPLE_TSV)
        bbox = blocks[0]["bbox"]
        self.assertEqual(len(bbox), 4)
        # x0 should be 10, y0 should be 20
        self.assertEqual(bbox[0], 10)
        self.assertEqual(bbox[1], 20)

    def test_low_confidence_ignored(self):
        tsv = SAMPLE_TSV.replace("90", "10").replace("85", "5")
        blocks = _parse_tsv_to_blocks(tsv)
        self.assertEqual(len(blocks), 0)


class TestDetectTables(unittest.TestCase):
    def _make_blocks(self, lines):
        return [
            {"text": line, "bbox": (0, i * 20, 100, (i + 1) * 20)}
            for i, line in enumerate(lines)
        ]

    def test_detects_two_row_table(self):
        blocks = self._make_blocks([
            "Name     Age     City",
            "Alice    30      NY",
        ])
        tables = _detect_tables(blocks)
        self.assertEqual(len(tables), 1)
        self.assertEqual(len(tables[0]["rows"]), 2)

    def test_no_table_in_prose(self):
        blocks = self._make_blocks([
            "This is a sentence.",
            "Another sentence here.",
            "And yet another one.",
        ])
        tables = _detect_tables(blocks)
        self.assertEqual(len(tables), 0)

    def test_non_consecutive_rows_split(self):
        blocks = self._make_blocks([
            "Col1  Col2",
            "A     B",
            "Only single column row",
            "X     Y",
            "M     N",
        ])
        tables = _detect_tables(blocks)
        # First pair is a table, then a break, then second pair is a table
        self.assertEqual(len(tables), 2)


class TestExtractImageFromPil(unittest.TestCase):
    def test_returns_expected_structure(self):
        from PIL import Image
        img = Image.new("RGB", (100, 50), color=(255, 255, 255))
        result = extract_image_from_pil(img)
        self.assertIn("text_blocks", result)
        self.assertIn("tables", result)
        self.assertIsInstance(result["text_blocks"], list)

    def test_text_block_content(self):
        from PIL import Image
        img = Image.new("RGB", (100, 50), color=(255, 255, 255))
        result = extract_image_from_pil(img)
        # Our stub returns "Hello World"
        texts = [b["text"] for b in result["text_blocks"]]
        self.assertIn("Hello World", texts)


class TestToWord(unittest.TestCase):
    def _make_doc(self, text_blocks=None, tables=None):
        return {
            "pages": [
                {
                    "page_num": 1,
                    "text_blocks": text_blocks or [],
                    "tables": tables or [],
                }
            ]
        }

    def test_returns_bytes(self):
        doc = self._make_doc(text_blocks=[
            {"text": "Hello", "size": 12.0, "bold": False, "italic": False}
        ])
        data = to_word(doc)
        self.assertIsInstance(data, bytes)
        # .docx files start with PK (ZIP magic)
        self.assertTrue(data[:2] == b"PK")

    def test_empty_document(self):
        data = to_word({"pages": []})
        self.assertIsInstance(data, bytes)

    def test_with_table(self):
        doc = self._make_doc(tables=[
            {"rows": [["Name", "Age"], ["Alice", "30"], ["Bob", "25"]]}
        ])
        data = to_word(doc)
        self.assertIsInstance(data, bytes)

    def test_multipage(self):
        doc = {
            "pages": [
                {"page_num": 1, "text_blocks": [{"text": "Page one", "size": 11.0, "bold": False, "italic": False}], "tables": []},
                {"page_num": 2, "text_blocks": [{"text": "Page two", "size": 11.0, "bold": False, "italic": False}], "tables": []},
            ]
        }
        data = to_word(doc)
        self.assertIsInstance(data, bytes)


class TestToExcel(unittest.TestCase):
    def _make_doc(self, text_blocks=None, tables=None):
        return {
            "pages": [
                {
                    "page_num": 1,
                    "text_blocks": text_blocks or [],
                    "tables": tables or [],
                }
            ]
        }

    def test_returns_bytes(self):
        doc = self._make_doc(text_blocks=[
            {"text": "Hello Excel", "size": 12.0, "bold": False, "italic": False, "bbox": (0, 0, 100, 20)}
        ])
        data = to_excel(doc)
        self.assertIsInstance(data, bytes)
        # .xlsx files start with PK (ZIP magic)
        self.assertTrue(data[:2] == b"PK")

    def test_with_table(self):
        doc = self._make_doc(tables=[
            {"rows": [["Product", "Price"], ["Widget", "9.99"]]}
        ])
        data = to_excel(doc)
        self.assertIsInstance(data, bytes)

    def test_multipage_creates_sheets(self):
        from openpyxl import load_workbook
        doc = {
            "pages": [
                {"page_num": 1, "text_blocks": [], "tables": [{"rows": [["A", "B"]]}]},
                {"page_num": 2, "text_blocks": [], "tables": [{"rows": [["C", "D"]]}]},
            ]
        }
        data = to_excel(doc)
        wb = load_workbook(io.BytesIO(data))
        self.assertIn("Page 1", wb.sheetnames)
        self.assertIn("Page 2", wb.sheetnames)

    def test_empty_document(self):
        data = to_excel({"pages": []})
        self.assertIsInstance(data, bytes)


class TestFlaskApp(unittest.TestCase):
    def setUp(self):
        # Import here so the pytesseract stub is already in place
        import app as app_module
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

    def test_index_returns_200(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"PDFExtracter", resp.data)

    def test_health_endpoint(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"ok", resp.data)

    def test_convert_no_file(self):
        resp = self.client.post("/convert", data={}, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"No file", resp.data)

    def test_convert_unsupported_type(self):
        data = {
            "file": (io.BytesIO(b"fake content"), "test.txt"),
            "output": "word",
        }
        resp = self.client.post(
            "/convert",
            data=data,
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Unsupported", resp.data)

    def test_convert_pdf_to_word(self):
        """
        Send a minimal valid single-page text PDF and expect a .docx back.
        We create the PDF bytes inline using PyMuPDF.
        """
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 100), "Hello from test PDF")
        pdf_bytes = doc.tobytes()
        doc.close()

        data = {
            "file": (io.BytesIO(pdf_bytes), "sample.pdf"),
            "output": "word",
        }
        resp = self.client.post(
            "/convert",
            data=data,
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("application/vnd.openxmlformats", resp.content_type)
        # .docx is a ZIP – check magic bytes
        self.assertTrue(resp.data[:2] == b"PK")

    def test_convert_pdf_to_excel(self):
        import fitz
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 100), "Name    Age\nAlice   30")
        pdf_bytes = doc.tobytes()
        doc.close()

        data = {
            "file": (io.BytesIO(pdf_bytes), "sample.pdf"),
            "output": "excel",
        }
        resp = self.client.post(
            "/convert",
            data=data,
            content_type="multipart/form-data",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml", resp.content_type)
        self.assertTrue(resp.data[:2] == b"PK")


if __name__ == "__main__":
    unittest.main()
