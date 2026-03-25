/* script.js – PDFExtracter frontend */

(function () {
  "use strict";

  const dropZone    = document.getElementById("dropZone");
  const fileInput   = document.getElementById("fileInput");
  const dropSelected = document.getElementById("dropSelected");
  const form        = document.getElementById("uploadForm");
  const convertBtn  = document.getElementById("convertBtn");
  const btnText     = convertBtn.querySelector(".btn-text");
  const spinner     = document.getElementById("spinner");

  // ── File name display ────────────────────────────────────────────────────

  function updateFileName(file) {
    if (file) {
      const sizeStr = file.size >= 1024 * 1024
      ? `${(file.size / (1024 * 1024)).toFixed(1)} MB`
      : `${(file.size / 1024).toFixed(1)} KB`;
    dropSelected.textContent = `✔ ${file.name} (${sizeStr})`;
    } else {
      dropSelected.textContent = "";
    }
  }

  fileInput.addEventListener("change", () => {
    updateFileName(fileInput.files[0] || null);
  });

  // ── Drag-and-drop ────────────────────────────────────────────────────────

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("drag-over");
  });

  dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("drag-over");
  });

  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("drag-over");
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      // Assign files to the hidden input via DataTransfer
      const dt = new DataTransfer();
      dt.items.add(files[0]);
      fileInput.files = dt.files;
      updateFileName(files[0]);
    }
  });

  // ── Output option highlight (fallback for browsers that don't support :has) ──

  document.querySelectorAll(".option-card").forEach((card) => {
    const radio = card.querySelector("input[type='radio']");
    radio.addEventListener("change", () => {
      document.querySelectorAll(".option-card").forEach((c) =>
        c.style.removeProperty("border-color")
      );
    });
  });

  // ── Form submit: show loading state ─────────────────────────────────────

  form.addEventListener("submit", (e) => {
    if (!fileInput.files || !fileInput.files[0]) {
      e.preventDefault();
      alert("Please select a file first.");
      return;
    }

    // Basic client-side file-size check (50 MB)
    const maxBytes = 50 * 1024 * 1024;
    if (fileInput.files[0].size > maxBytes) {
      e.preventDefault();
      alert("File is too large. Maximum allowed size is 50 MB.");
      return;
    }

    btnText.textContent = "Converting…";
    spinner.classList.remove("hidden");
    convertBtn.disabled = true;

    // Re-enable after 60 s as a safety timeout (in case download was cancelled)
    setTimeout(() => {
      btnText.textContent = "Convert & Download";
      spinner.classList.add("hidden");
      convertBtn.disabled = false;
    }, 60000);
  });
})();
