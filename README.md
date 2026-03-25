# PDFExtracter

A Flask web application that lets users upload **PDF files** (including scanned,
image-based PDFs) and **image files** (JPEG, PNG, TIFF, BMP, WEBP), extract
their content—text, tables, and formatting—and download the result as a
**Microsoft Word (.docx)** or **Excel (.xlsx)** file.

---

## Features

| Feature | Details |
|---|---|
| File upload | PDF, JPEG, PNG, TIFF, BMP, WEBP (up to 50 MB) |
| Text-based PDF extraction | pdfplumber + PyMuPDF – preserves font name, size, bold, italic |
| Scanned / image-based PDF | Auto-detected; pages rendered and processed with Tesseract OCR |
| Pure image files | OCR via Tesseract (pytesseract) |
| Table detection | pdfplumber structured-table extraction for text PDFs; heuristic multi-space column detection for OCR output |
| Word output | .docx via python-docx; heading styles, bold/italic runs, styled table grid |
| Excel output | .xlsx via openpyxl; one sheet per page, header row highlighted, auto-column widths |
| Multi-page support | All pages extracted; Word uses page breaks, Excel uses separate sheets |
| Extensible | Modular `extractor/` package – add new converters without touching core |

---

## Quick Start

### 1. Install system dependencies

```bash
# Ubuntu / Debian
sudo apt-get install -y tesseract-ocr
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the application

```bash
python app.py
```

The app is now available at `http://localhost:5000`.

### 4. (Optional) Set environment variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `5000` | TCP port to listen on |
| `SECRET_KEY` | `dev-secret-change-me` | Flask session secret – **change in production** |

---

## Project Structure

```
PDFExtracter/
├── app.py                  # Flask application & routes
├── requirements.txt
├── extractor/
│   ├── __init__.py         # Public API: extract_pdf, extract_image, to_word, to_excel
│   ├── pdf_extractor.py    # Text-based PDF extraction (pdfplumber + PyMuPDF)
│   ├── image_extractor.py  # OCR-based extraction (pytesseract / Tesseract)
│   ├── word_converter.py   # Convert extracted content → .docx
│   └── excel_converter.py  # Convert extracted content → .xlsx
├── templates/
│   └── index.html          # Upload UI
├── static/
│   ├── style.css
│   └── script.js
└── tests/
    └── test_extractors.py  # Unit & integration tests
```

---

## Running Tests

```bash
pip install pytest
python -m pytest tests/ -v
```

---

## Extending

To add a new output format (e.g., CSV):

1. Create `extractor/csv_converter.py` with a `to_csv(document) -> bytes` function.
2. Register it in `extractor/__init__.py`.
3. Add the new format option to the `/convert` route in `app.py`.
4. Add the radio button in `templates/index.html`.
