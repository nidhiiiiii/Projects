import io
from PIL import Image


def reduce_image(data: bytes, filename: str, target_fraction: float) -> bytes:
    ext = filename.rsplit(".", 1)[-1].lower()
    fmt = "JPEG" if ext in ("jpg", "jpeg") else "PNG"

    target_bytes = int(len(data) * target_fraction)
    # Never try to go below 1 KB — protect tiny files
    target_bytes = max(target_bytes, 1024)

    img = Image.open(io.BytesIO(data))

    # Strip EXIF / extra metadata (saves space, improves privacy)
    img = _strip_metadata(img)

    if fmt == "JPEG":
        return _compress_jpeg(img, target_bytes)
    else:
        return _compress_png(img, target_bytes)


def _strip_metadata(img: Image.Image) -> Image.Image:
    clean = Image.new(img.mode, img.size)
    clean.putdata(list(img.getdata()))
    # Preserve palette for palette-mode images
    if img.mode == "P" and img.palette:
        clean.putpalette(img.palette.data)
    return clean


def _compress_jpeg(img: Image.Image, target_bytes: int) -> bytes:
    # Convert palette / RGBA to RGB for JPEG compatibility
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    lo, hi = 1, 95
    best = None

    for _ in range(12):  # 12 iterations → quality precision of ~0.02%
        mid = (lo + hi) // 2
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=mid, optimize=True)
        size = buf.tell()

        if size <= target_bytes:
            best = buf.getvalue()
            lo = mid + 1  # can afford higher quality
        else:
            hi = mid - 1

    if best is None:
        # Even quality=1 is too large — scale resolution down
        scale = (target_bytes / _jpeg_size(img, 1)) ** 0.5
        scale = max(0.1, min(scale, 1.0))
        new_w = max(1, int(img.width * scale))
        new_h = max(1, int(img.height * scale))
        img = img.resize((new_w, new_h), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=1, optimize=True)
        best = buf.getvalue()

    return best


def _jpeg_size(img: Image.Image, quality: int) -> int:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.tell()


def _compress_png(img: Image.Image, target_bytes: int) -> bytes:
    def png_at_scale(scale: float) -> bytes:
        w = max(1, int(img.width * scale))
        h = max(1, int(img.height * scale))
        resized = img.resize((w, h), Image.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG", optimize=True, compress_level=9)
        return buf.getvalue()

    lo, hi = 0.05, 1.0
    best = None

    for _ in range(14):
        mid = (lo + hi) / 2
        result = png_at_scale(mid)
        if len(result) <= target_bytes:
            best = result
            lo = mid
        else:
            hi = mid

    if best is None:
        best = png_at_scale(0.05)

    return best
