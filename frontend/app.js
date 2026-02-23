const API_BASE = "";  // same-origin; change to "http://localhost:8000" for dev

// ---- DOM references ----
const themeToggle   = document.getElementById("themeToggle");
const dropZone      = document.getElementById("dropZone");
const fileInput     = document.getElementById("fileInput");
const fileInfo      = document.getElementById("fileInfo");
const fileIcon      = document.getElementById("fileIcon");
const fileName      = document.getElementById("fileName");
const fileSizeOrig  = document.getElementById("fileSizeOrig");
const clearBtn      = document.getElementById("clearBtn");
const controls      = document.getElementById("controls");
const presets       = document.getElementById("presets");
const pctSlider     = document.getElementById("pctSlider");
const pctNumber     = document.getElementById("pctNumber");
const sizePreview   = document.getElementById("sizePreview");
const origSizeVal   = document.getElementById("origSizeVal");
const estSizeVal    = document.getElementById("estSizeVal");
const pctDisplay    = document.getElementById("pctDisplay");
const sizeBarFill   = document.getElementById("sizeBarFill");
const errorMsg      = document.getElementById("errorMsg");
const progressWrap  = document.getElementById("progressWrap");
const progressFill  = document.getElementById("progressFill");
const progressLabel = document.getElementById("progressLabel");
const reduceBtn     = document.getElementById("reduceBtn");
const resultCard    = document.getElementById("resultCard");
const statOriginal  = document.getElementById("statOriginal");
const statReduced   = document.getElementById("statReduced");
const statSaved     = document.getElementById("statSaved");
const downloadBtn   = document.getElementById("downloadBtn");

// ---- App state ----
let selectedFile = null;
let currentPct   = 50;
let estimateTimer = null;  // debounce handle

// ---- Theme toggle ----
themeToggle.addEventListener("click", () => {
  const html = document.documentElement;
  const isDark = html.dataset.theme === "dark";
  html.dataset.theme = isDark ? "light" : "dark";
  themeToggle.textContent = isDark ? "🌙 Dark" : "☀️ Light";
});

// ---- Drag and drop ----
dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropZone.classList.add("dragover");
});

dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));

dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("dragover");
  const f = e.dataTransfer.files[0];
  if (f) handleFileSelected(f);
});

fileInput.addEventListener("change", () => {
  if (fileInput.files[0]) handleFileSelected(fileInput.files[0]);
});

clearBtn.addEventListener("click", resetState);

// ---- Percentage controls ----
presets.addEventListener("click", (e) => {
  const btn = e.target.closest(".preset-btn");
  if (!btn) return;

  // Deactivate all, activate clicked
  presets.querySelectorAll(".preset-btn").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");

  const pct = parseInt(btn.dataset.pct, 10);
  setPct(pct);
});

pctSlider.addEventListener("input", () => {
  const val = parseInt(pctSlider.value, 10);
  setPct(val, "slider");
});

pctNumber.addEventListener("input", () => {
  const val = Math.min(99, Math.max(1, parseInt(pctNumber.value, 10) || 1));
  setPct(val, "number");
});

reduceBtn.addEventListener("click", runReduction);

// ---- File selection handler ----
function handleFileSelected(file) {
  const allowed = ["image/jpeg", "image/png", "application/pdf", "image/svg+xml"];
  // Also allow by extension since some OS give wrong MIME
  const ext = file.name.split(".").pop().toLowerCase();
  const allowedExts = ["jpg", "jpeg", "png", "pdf", "svg"];

  if (!allowed.includes(file.type) && !allowedExts.includes(ext)) {
    showError("Unsupported file type. Please upload a JPEG, PNG, PDF, or SVG.");
    return;
  }

  selectedFile = file;
  hideError();
  resetResult();

  // Show file info row, hide drop zone
  dropZone.style.display = "none";
  fileInfo.classList.add("visible");
  fileName.textContent = file.name;
  fileSizeOrig.textContent = `Original size: ${formatBytes(file.size)}`;
  fileIcon.textContent = getFileIcon(ext);

  // Show controls and size preview
  controls.style.display = "block";
  sizePreview.classList.add("visible");

  updateSizePreview();
  updateReduceBtn(true);
}

// ---- Percentage setter — syncs slider, number, and preset buttons ----
function setPct(val, source) {
  currentPct = Math.min(99, Math.max(1, val));

  if (source !== "slider") pctSlider.value = currentPct;
  if (source !== "number") pctNumber.value = currentPct;

  // Sync preset highlights
  presets.querySelectorAll(".preset-btn").forEach(b => {
    b.classList.toggle("active", parseInt(b.dataset.pct, 10) === currentPct);
  });

  updateSizePreview();
  resetResult();
}

// ---- Live size preview (debounced) ----
function updateSizePreview() {
  if (!selectedFile) return;

  pctDisplay.textContent = `${currentPct}%`;
  origSizeVal.textContent = formatBytes(selectedFile.size);

  // Simple client-side estimate (matches what server will use)
  const estimated = Math.max(
    Math.round(selectedFile.size * currentPct / 100),
    100 * 1024  // 100 KB floor
  );

  const floorApplied = estimated === 100 * 1024 && selectedFile.size * currentPct / 100 < 100 * 1024;
  estSizeVal.textContent = formatBytes(estimated) + (floorApplied ? " (minimum)" : "");
  estSizeVal.className = "size-value " + (floorApplied ? "warning" : "reduced");

  // Width of bar = percentage of original we're keeping
  sizeBarFill.style.width = `${Math.min(100, currentPct)}%`;
}

// ---- Run compression ----
async function runReduction() {
  if (!selectedFile) return;

  hideError();
  resetResult();
  setLoading(true);

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("percentage", currentPct);

  try {
    animateProgress();

    const response = await fetch(`${API_BASE}/api/reduce`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const err = await response.json().catch(() => ({ detail: "Unknown error" }));
      throw new Error(err.detail || `Server error ${response.status}`);
    }

    // Extract size headers set by backend
    const originalSize = parseInt(response.headers.get("X-Original-Size") || "0", 10);
    const reducedSize  = parseInt(response.headers.get("X-Reduced-Size")  || "0", 10);
    const origHuman    = response.headers.get("X-Original-Human") || formatBytes(originalSize);
    const redHuman     = response.headers.get("X-Reduced-Human")  || formatBytes(reducedSize);

    const blob = await response.blob();
    const url  = URL.createObjectURL(blob);

    // Show result card
    statOriginal.textContent = origHuman;
    statReduced.textContent  = redHuman;
    const savedPct = originalSize > 0 ? Math.round((1 - reducedSize / originalSize) * 100) : 0;
    statSaved.textContent = `${savedPct}%`;

    // Build download filename
    const origName = selectedFile.name;
    const dotIdx   = origName.lastIndexOf(".");
    const outName  = dotIdx > -1
      ? `${origName.slice(0, dotIdx)}_reduced${origName.slice(dotIdx)}`
      : `${origName}_reduced`;

    downloadBtn.href     = url;
    downloadBtn.download = outName;
    resultCard.classList.add("visible");

  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

// ---- UI helpers ----
function setLoading(on) {
  reduceBtn.disabled = on;
  if (on) {
    progressWrap.classList.add("visible");
    reduceBtn.textContent = "Processing…";
    progressFill.style.width = "0%";
  } else {
    progressWrap.classList.remove("visible");
    progressFill.style.width = "0%";
    updateReduceBtn(!!selectedFile);
  }
}

function animateProgress() {
  // Fake progress animation — real progress isn't available with fetch
  let pct = 0;
  const id = setInterval(() => {
    pct = Math.min(pct + Math.random() * 12, 85);
    progressFill.style.width = `${pct}%`;
    progressLabel.textContent = pct < 40 ? "Uploading…" : "Compressing…";
    if (pct >= 85) clearInterval(id);
  }, 200);
}

function updateReduceBtn(hasFile) {
  reduceBtn.disabled = !hasFile;
  reduceBtn.textContent = hasFile ? `Reduce to ${currentPct}%` : "Select a file to get started";
}

function showError(msg) {
  errorMsg.textContent = msg;
  errorMsg.classList.add("visible");
}

function hideError() {
  errorMsg.classList.remove("visible");
  errorMsg.textContent = "";
}

function resetResult() {
  resultCard.classList.remove("visible");
  if (downloadBtn.href.startsWith("blob:")) URL.revokeObjectURL(downloadBtn.href);
  downloadBtn.href = "#";
}

function resetState() {
  selectedFile = null;
  fileInput.value = "";
  dropZone.style.display = "block";
  fileInfo.classList.remove("visible");
  controls.style.display = "none";
  sizePreview.classList.remove("visible");
  hideError();
  resetResult();
  setLoading(false);
  updateReduceBtn(false);
}

function formatBytes(n) {
  if (n < 1024)        return `${n} B`;
  if (n < 1024 ** 2)   return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 ** 2).toFixed(2)} MB`;
}

function getFileIcon(ext) {
  const map = { jpg: "🖼️", jpeg: "🖼️", png: "🖼️", pdf: "📕", svg: "🔷" };
  return map[ext] || "📄";
}

// Sync reduce button label when pct changes
pctSlider.addEventListener("input", () => updateReduceBtn(!!selectedFile));
pctNumber.addEventListener("input", () => updateReduceBtn(!!selectedFile));
presets.addEventListener("click", () => updateReduceBtn(!!selectedFile));
