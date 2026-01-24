# FileSquish — File Size Reducer

Compress **JPEG, PNG, PDF, and SVG** files to a target percentage of their original size.
Two interfaces: a **web frontend** (served by FastAPI) and a **CLI** tool.

---

## Project Structure

```
size-reducer/
├── backend/
│   ├── app.py                  ← FastAPI server + REST API
│   ├── requirements.txt
│   └── reducers/
│       ├── image_reducer.py    ← JPEG/PNG compression (Pillow)
│       ├── pdf_reducer.py      ← PDF compression (pypdf + Pillow)
│       └── svg_reducer.py      ← SVG minification (xml.dom)
├── frontend/
│   ├── index.html              ← Single-page UI
│   ├── app.js                  ← All frontend logic
│   └── style.css               ← Dark/light theme
├── cli/
│   └── reducer.py              ← Click CLI (reduce / batch / info)
└── README.md
```

---

## Setup

```bash
# From the size-reducer/ directory:
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
```

---

## Running the Web App

```bash
cd backend
uvicorn app:app --reload --port 8000
```

Then open **http://localhost:8000** in your browser.

### What you can do:
- Drag & drop or click to upload a JPEG, PNG, PDF, or SVG
- Pick a preset (25%, 50%, 75%, 90%) or type any percentage 1–99
- See the **live estimated output size** before committing
- Click **Reduce** — the backend compresses and sends back the file
- Click **Download Reduced File** to save it

---

## CLI Usage

```bash
cd cli
```

### Reduce a single file

```bash
python reducer.py reduce photo.jpg --perc 50
# Output:
#   File:       photo.jpg
#   Target:     50% of original size
#   Output:     photo_reduced.jpg
#   Compressing  [####################################]  100%
#
#   Original:   2.50 MB
#   Reduced:    1.25 MB  (50.0% of original)
#   Saved:      1.25 MB  (50.0% smaller)
#   [██████████░░░░░░░░░░]
#
#   ✓  Saved to: photo_reduced.jpg
```

```bash
# Custom output path
python reducer.py reduce report.pdf --perc 70 --output small_report.pdf

# SVG minification
python reducer.py reduce logo.svg --perc 60
```

### Batch processing

```bash
# Reduce multiple files
python reducer.py batch *.jpg --perc 50

# Save to a different directory
python reducer.py batch *.png --perc 75 --output-dir ./compressed/

# Mixed file types
python reducer.py batch a.pdf b.png c.svg --perc 80
```

### Show size estimates without compressing

```bash
python reducer.py info photo.jpg
# Output:
#   File:   photo.jpg
#   Size:   2.50 MB
#   Type:   image
#
#   Estimates:
#    25% → 640.00 KB
#    50% → 1.25 MB
#    75% → 1.88 MB
#    90% → 2.25 MB
```

---

## How Compression Works

| File Type | Method |
|-----------|--------|
| **JPEG**  | Binary-search on quality parameter (1–95). If quality=1 still too large, scales down resolution. |
| **PNG**   | Lossless format — binary-search on resolution scale factor, max PNG compression level. |
| **PDF**   | Strips metadata, re-compresses embedded images as JPEG at derived quality. |
| **SVG**   | Minifies XML: removes comments, metadata tags, collapses whitespace, shortens numbers. |

### Limits
- **Minimum output**: 100 KB (files won't be reduced below this floor)
- **Maximum upload** (web): 300 MB
- **Maximum input** (CLI): 500 MB

---

## API Reference (for developers)

### `POST /api/reduce`
Upload a file and receive the compressed version as a download.

**Form fields:**
- `file` — the file to compress
- `percentage` — integer 1–99

**Response headers:**
- `X-Original-Size` / `X-Original-Human`
- `X-Reduced-Size` / `X-Reduced-Human`
- `X-Actual-Percentage` — actual achieved compression (may differ from requested)

### `POST /api/estimate`
Returns size estimate as JSON without processing the file.

```json
{
  "original_bytes": 2621440,
  "original_human": "2.50 MB",
  "estimated_bytes": 1310720,
  "estimated_human": "1.25 MB",
  "percentage": 50,
  "file_type": "jpeg",
  "min_floor_applied": false
}
```

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `fastapi` | Web framework |
| `uvicorn` | ASGI server |
| `Pillow` | Image compression (JPEG/PNG) |
| `pypdf` | PDF reading/writing |
| `click` | CLI framework |
| `python-multipart` | File upload parsing |
