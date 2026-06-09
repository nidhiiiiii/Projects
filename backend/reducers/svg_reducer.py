import re
import xml.dom.minidom as minidom
from xml.dom import Node


def reduce_svg(data: bytes, target_fraction: float) -> bytes:
    text = data.decode("utf-8", errors="replace")

    # Parse and clean via DOM
    try:
        dom = minidom.parseString(text.encode("utf-8"))
        _remove_comments(dom)
        _remove_metadata_nodes(dom)
        _remove_empty_attributes(dom)
        cleaned = dom.toxml(encoding=None)  # returns str
    except Exception:
        # Fallback: regex-only minification on unparseable SVG
        cleaned = text

    # Regex passes on the serialized string
    cleaned = _minify_text(cleaned, aggressive=(target_fraction < 0.5))

    return cleaned.encode("utf-8")


def _remove_comments(dom: minidom.Document) -> None:
    to_remove = []
    _collect_nodes(dom, Node.COMMENT_NODE, to_remove)
    for node in to_remove:
        node.parentNode.removeChild(node)


def _remove_metadata_nodes(dom: minidom.Document) -> None:
    tags = {"metadata", "title", "desc"}
    to_remove = []
    svg_root = dom.documentElement
    for child in list(svg_root.childNodes):
        if child.nodeType == Node.ELEMENT_NODE and child.localName in tags:
            to_remove.append(child)
    for node in to_remove:
        svg_root.removeChild(node)


def _remove_empty_attributes(dom: minidom.Document) -> None:
    for elem in dom.getElementsByTagName("*"):
        to_remove = [
            attr.name
            for attr in elem.attributes.values()
            if attr.value == ""
        ]
        for name in to_remove:
            elem.removeAttribute(name)


def _collect_nodes(node, node_type: int, result: list) -> None:
    if node.nodeType == node_type:
        result.append(node)
    for child in node.childNodes:
        _collect_nodes(child, node_type, result)


def _minify_text(svg: str, aggressive: bool = False) -> str:
    # Remove XML declaration if present (saves ~40 bytes)
    svg = re.sub(r'<\?xml[^?]*\?>\s*', '', svg)

    # Collapse whitespace between tags
    svg = re.sub(r'>\s+<', '><', svg)

    # Remove leading/trailing whitespace inside attribute values that are just spaces
    svg = re.sub(r'\s{2,}', ' ', svg)

    # Shorten numbers: remove trailing zeros after decimal (0.500 → .5, 1.0 → 1)
    svg = re.sub(r'\b0+(\.\d)', r'\1', svg)          # 0.5 → .5
    svg = re.sub(r'(\.\d*?)0+\b', r'\1', svg)         # 1.500 → 1.5
    svg = re.sub(r'(\d)\.0+\b', r'\1', svg)           # 1.0 → 1

    if aggressive:
        # Remove sodipodi / inkscape namespace attributes (Inkscape artifacts)
        svg = re.sub(r'\s+(?:sodipodi|inkscape):[^=]+="[^"]*"', '', svg)
        # Remove dc: / cc: / rdf: namespace junk
        svg = re.sub(r'\s+(?:dc|cc|rdf):[^=]+="[^"]*"', '', svg)
        # Strip version attribute from <svg>
        svg = re.sub(r'(<svg[^>]*)\s+version="[^"]*"', r'\1', svg)

    return svg.strip()
