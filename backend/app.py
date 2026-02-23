import os
import io
import math
from pathlib import Path
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from reducers import reduce_image, reduce_pdf, reduce_svg

app = FastAPI(title="File Size Reducer", version="1.0.0")

# Allow all origins during development (tighten in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Constants ---
MIN_OUTPUT_BYTES = 1024 * 100   # 100 KB floor — refuse to go below this
MAX_UPLOAD_BYTES = 1024 * 1024 * 300  # 300 MB ceiling

SUPPORTED_TYPES = {
    "image/jpeg": "jpeg",
    "image/png": "png",
    "application/pdf": "pdf",
    "image/svg+xml": "svg",
}

EXTENSION_MAP = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf",
    "svg": "image/svg+xml",
}


def _detect_mime(filename: str, provided_type: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return EXTENSION_MAP.get(ext, provided_type)


def _format_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    elif n < 1024 ** 2:
        return f"{n / 1024:.1f} KB"
    else:
        return f"{n / (1024 ** 2):.2f} MB"


# --- Endpoints ---

@app.post("/api/estimate")
async def estimate(
    file: UploadFile = File(...),
    percentage: int = Form(...),
):
   
    if not (1 <= percentage <= 99):
        raise HTTPException(400, "Percentage must be between 1 and 99.")

    data = await file.read()
    original = len(data)
    estimated = int(original * percentage / 100)
    estimated = max(estimated, MIN_OUTPUT_BYTES)

    mime = _detect_mime(file.filename or "", file.content_type or "")
    if mime not in SUPPORTED_TYPES:
        raise HTTPException(415, f"Unsupported file type: {mime}")

    return {
        "original_bytes": original,
        "original_human": _format_bytes(original),
        "estimated_bytes": estimated,
        "estimated_human": _format_bytes(estimated),
        "percentage": percentage,
        "file_type": SUPPORTED_TYPES[mime],
        "min_floor_applied": estimated == MIN_OUTPUT_BYTES,
    }


@app.post("/api/reduce")
async def reduce(
    file: UploadFile = File(...),
    percentage: int = Form(...),
):
    
    if not (1 <= percentage <= 99):
        raise HTTPException(400, "Percentage must be between 1 and 99.")

    data = await file.read()

    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"File too large. Maximum: {_format_bytes(MAX_UPLOAD_BYTES)}")

    mime = _detect_mime(file.filename or "upload", file.content_type or "")
    if mime not in SUPPORTED_TYPES:
        raise HTTPException(415, f"Unsupported file type. Allowed: JPEG, PNG, PDF, SVG.")

    target_fraction = percentage / 100.0
    original_size = len(data)
    file_type = SUPPORTED_TYPES[mime]

    try:
        if file_type in ("jpeg", "png"):
            result = reduce_image(data, file.filename or "image.jpg", target_fraction)
        elif file_type == "pdf":
            result = reduce_pdf(data, target_fraction)
        elif file_type == "svg":
            result = reduce_svg(data, target_fraction)
        else:
            raise HTTPException(500, "Internal routing error.")
    except Exception as e:
        raise HTTPException(500, f"Compression failed: {str(e)}")

    # Enforce minimum size floor
    if len(result) < MIN_OUTPUT_BYTES and original_size >= MIN_OUTPUT_BYTES:
        raise HTTPException(
            422,
            f"Requested reduction would make file smaller than the minimum allowed "
            f"({_format_bytes(MIN_OUTPUT_BYTES)}). Try a higher percentage."
        )

    # Build output filename: original_reduced.ext
    orig_name = file.filename or "file"
    if "." in orig_name:
        base, ext = orig_name.rsplit(".", 1)
        out_name = f"{base}_reduced.{ext}"
    else:
        out_name = f"{orig_name}_reduced"

    actual_pct = round(len(result) / original_size * 100, 1) if original_size else 0

    return Response(
        content=result,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{out_name}"',
            "X-Original-Size": str(original_size),
            "X-Reduced-Size": str(len(result)),
            "X-Actual-Percentage": str(actual_pct),
            "X-Original-Human": _format_bytes(original_size),
            "X-Reduced-Human": _format_bytes(len(result)),
        },
    )


# --- Serve frontend ---
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    async def serve_frontend():
        return FileResponse(str(FRONTEND_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
