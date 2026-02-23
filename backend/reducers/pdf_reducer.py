import io
import zlib
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    EncodedStreamObject,
    NameObject,
    ArrayObject,
)
from PIL import Image


def reduce_pdf(data: bytes, target_fraction: float) -> bytes:
    reader = PdfReader(io.BytesIO(data))
    writer = PdfWriter()

    # Copy all pages
    for page in reader.pages:
        writer.add_page(page)

    # Step 1: Strip metadata
    writer.add_metadata({})

    # Step 2: Compress embedded images
    # Quality derived from fraction — lower fraction = more aggressive compression
    img_quality = max(10, int(target_fraction * 90))
    _compress_pdf_images(writer, img_quality)

    # Step 3: Write with compression
    out = io.BytesIO()
    writer.write(out)
    result = out.getvalue()

    return result


def _compress_pdf_images(writer: PdfWriter, quality: int) -> None:
    for page in writer.pages:
        if "/Resources" not in page:
            continue
        resources = page["/Resources"]
        if "/XObject" not in resources:
            continue

        xobjects = resources["/XObject"].get_object()
        for name in list(xobjects.keys()):
            obj = xobjects[name].get_object()
            if obj.get("/Subtype") != "/Image":
                continue

            # Extract raw image bytes
            try:
                raw = obj.get_data()
            except Exception:
                continue

            # Determine color mode from PDF color space
            cs = obj.get("/ColorSpace")
            mode = "RGB"
            if cs == "/DeviceGray" or (isinstance(cs, ArrayObject) and str(cs[0]) == "/DeviceGray"):
                mode = "L"

            width = int(obj["/Width"])
            height = int(obj["/Height"])

            try:
                # Try opening as-is first (handles JPEG streams)
                pil_img = Image.open(io.BytesIO(raw))
            except Exception:
                try:
                    # Fallback: treat as raw pixel data
                    pil_img = Image.frombytes(mode, (width, height), raw)
                except Exception:
                    continue  # Skip images we can't decode

            # Convert to RGB for JPEG output
            if pil_img.mode not in ("RGB", "L"):
                pil_img = pil_img.convert("RGB")

            compressed = io.BytesIO()
            pil_img.save(compressed, format="JPEG", quality=quality, optimize=True)
            compressed_data = compressed.getvalue()

            # Only swap if we actually made it smaller
            if len(compressed_data) >= len(raw):
                continue

            # Build replacement image stream object
            new_obj = DecodedStreamObject()
            new_obj._data = compressed_data
            new_obj.update({
                NameObject("/Type"): NameObject("/XObject"),
                NameObject("/Subtype"): NameObject("/Image"),
                NameObject("/Width"): obj["/Width"],
                NameObject("/Height"): obj["/Height"],
                NameObject("/ColorSpace"): NameObject(
                    "/DeviceGray" if pil_img.mode == "L" else "/DeviceRGB"
                ),
                NameObject("/BitsPerComponent"): obj.get("/BitsPerComponent", NameObject("8")),
                NameObject("/Filter"): NameObject("/DCTDecode"),
            })
            xobjects[name] = new_obj
