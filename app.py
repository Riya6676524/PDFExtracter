"""
app.py – PDFExtracter Flask application
Upload a PDF or image, extract its content, download as Word or Excel.
"""

from __future__ import annotations

import logging
import os
import tempfile
import uuid
from pathlib import Path

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from extractor import extract_image, extract_pdf, to_excel, to_word

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

# ── Configuration ──────────────────────────────────────────────────────────────
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB
ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tiff", ".tif", ".bmp", ".webp"}

app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES


def _allowed(filename: str) -> bool:
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


# ── Routes ─────────────────────────────────────────────────────────────────────


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/convert", methods=["POST"])
def convert():
    """
    Accepts a multipart/form-data POST with:
      - file   : the uploaded PDF or image
      - output : "word" | "excel"
    Returns the converted file as an attachment download.
    """
    if "file" not in request.files:
        flash("No file part in the request.", "error")
        return redirect(url_for("index"))

    uploaded = request.files["file"]
    if not uploaded.filename:
        flash("No file selected.", "error")
        return redirect(url_for("index"))

    if not _allowed(uploaded.filename):
        flash(
            f"Unsupported file type '{Path(uploaded.filename).suffix}'. "
            "Please upload a PDF or image (JPEG, PNG, TIFF, BMP, WEBP).",
            "error",
        )
        return redirect(url_for("index"))

    output_format = request.form.get("output", "word").lower()
    if output_format not in ("word", "excel"):
        flash("Invalid output format selected.", "error")
        return redirect(url_for("index"))

    suffix = Path(uploaded.filename).suffix.lower()

    # Save upload to a temporary file
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp_path = tmp.name
        uploaded.save(tmp_path)

    try:
        # Extract content
        if suffix == ".pdf":
            logger.info("Extracting PDF: %s", uploaded.filename)
            document = extract_pdf(tmp_path)
        else:
            logger.info("Extracting image: %s", uploaded.filename)
            document = extract_image(tmp_path)

        # Convert to requested format
        if output_format == "word":
            data = to_word(document)
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            out_suffix = ".docx"
        else:
            data = to_excel(document)
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            out_suffix = ".xlsx"

        stem = Path(uploaded.filename).stem
        download_name = f"{stem}_extracted{out_suffix}"

        import io

        return send_file(
            io.BytesIO(data),
            mimetype=mime,
            as_attachment=True,
            download_name=download_name,
        )

    except Exception as exc:
        logger.exception("Conversion failed for %s", uploaded.filename)
        flash(f"Conversion failed: {exc}", "error")
        return redirect(url_for("index"))

    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
