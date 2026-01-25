# Reducer modules: image, pdf, svg
from .image_reducer import reduce_image
from .pdf_reducer import reduce_pdf
from .svg_reducer import reduce_svg

__all__ = ["reduce_image", "reduce_pdf", "reduce_svg"]
