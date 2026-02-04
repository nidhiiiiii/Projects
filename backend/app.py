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
