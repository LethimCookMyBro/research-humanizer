"""Read only static SVG structure. Never open references or return source markup."""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

from rh3.core import sha
from rh3.visual_plot import contrast, size, text_width
from rh3.visual_png import inspect_png
from rh3.xml_reader import parse_xml

NS = "{http://www.w3.org/2000/svg}"
TAGS = {
    "svg",
    "title",
    "desc",
    "g",
    "text",
    "tspan",
    "line",
    "rect",
    "circle",
    "path",
    "ellipse",
    "polyline",
    "polygon",
    "marker",
    "defs",
}
LOCAL_URL = re.compile(r"url\(#([A-Za-z_][A-Za-z0-9_.-]*)\)")
MEASURE = re.compile(r"([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)(mm|cm|in|px|pt)?")
PX = {"px": 1, "pt": 96 / 72, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96, None: 1}


def parse_svg(data):
    if len(data) > 4 * 1024 * 1024:
        raise ValueError("SVG exceeds 4 MiB")
    text = data.decode("utf-8-sig").strip()
    text = re.sub(r"^<\?xml\s+[^?]*\?>", "", text, count=1)
    if "<?" in text or text.count("<") > 20000:
        raise ValueError("provide bounded static SVG without DTDs, entities or processing instructions")
    try:
        root = parse_xml(text, max_elements=20_000, max_depth=32)
    except ET.ParseError as exc:
        raise ValueError("invalid SVG XML") from exc
    stack = [(root, 1)]
    ids = set()
    while stack:
        node, depth = stack.pop()
        tag = node.tag.removeprefix(NS)
        if depth > 32 or tag not in TAGS or (tag == "svg") != (node is root):
            raise ValueError("unsupported SVG element, root or nesting")
        for key, value in node.attrib.items():
            if (
                key.lower().startswith(("on", "href", "src", "style", "{"))
                or len(key) > 100
                or (re.search(r"url\s*\(", value, re.I) and not LOCAL_URL.fullmatch(value))
            ):
                raise ValueError("use static SVG attributes without executable styles or external references")
        if "id" in node.attrib:
            if node.get("id") in ids:
                raise ValueError("duplicate SVG id")
            ids.add(node.get("id"))
        stack.extend((c, depth + 1) for c in node)
    return root


def _sequence(root):
    return [
        (
            e.tag,
            e.attrib,
            len(e),
            e.text if (e.text or "").strip() else "",
            e.tail if (e.tail or "").strip() else "",
        )
        for e in root.iter()
    ]


def compare_export(expected, actual, note):
    if actual.get("data-format") != expected.get("data-format"):
        note(
            "VISUAL_SVG_UNCHECKED",
            "Unrecognized export. Coordinates could not be matched to CSV.",
            "Compare the original plotted CSV or supply the saved chart from this renderer.",
        )
        return None
    wanted, found = _sequence(expected), _sequence(actual)
    if wanted == found:
        return True
    idx = next(
        (i for i, pair in enumerate(zip(wanted, found, strict=False), 1) if pair[0] != pair[1]),
        min(len(wanted), len(found)) + 1,
    )
    detail = "element count"
    if idx <= min(len(found), len(wanted)):
        tag, expected_attrs, *_ = wanted[idx - 1]
        actual_attrs = found[idx - 1][1]
        changes = [k for k, v in expected_attrs.items() if actual_attrs.get(k) != v]
        detail = f"{tag.removeprefix(NS)}: " + (
            ", ".join(changes) if changes else "structure, text or extra attributes"
        )
        if "data-row" in expected_attrs:
            detail += ", CSV record " + expected_attrs["data-row"]
    note(
        "VISUAL_SVG_MISMATCH",
        f"Saved SVG deviates from the CSV render at element {idx} ({detail}).",
        "Compare geometry, series, styles, scale, labels and export order before reuse.",
        "major",
    )
    return False


def _num(value):
    n = float(value)
    if not math.isfinite(n) or abs(n) > 1e10:
        raise ValueError("SVG coordinate must be finite and bounded")
    return n


def _length(value):
    result = MEASURE.fullmatch(value)
    if not result:
        raise ValueError("unsupported SVG measurement")
    return _num(result[1]) * PX[result[2]]


def _viewport(root):
    if "viewBox" in root.attrib:
        numbers = re.split(r"[\s,]+", root.get("viewBox").strip())
        if len(numbers) != 4:
            raise ValueError("invalid SVG viewBox")
        x, y, w, h = map(_num, numbers)
    else:
        x = y = 0
        w, h = _length(root.get("width", "")), _length(root.get("height", ""))
    if min(w, h) < 0.001:
        raise ValueError("invalid SVG dimensions")
    return x, y, w, h


def _overlap(box, other):
    x1, y1, x2, y2 = box
    a1, b1, a2, b2 = other
    return min(x2, a2) > max(x1, a1) and min(y2, b2) > max(y1, b1)


def _bounds(node, font, anchor):
    tag = node.tag.removeprefix(NS)

    def n(key):
        return _num(node.get(key, "0"))

    if tag == "text" and (node.text or "").strip():
        width = text_width(node.text, font)
        left = n("x") - {"middle": 0.5, "start": 0, "end": 1}.get(anchor, 0) * width
        return left, n("y") - font, left + width, n("y") + 0.2 * font
    if tag == "rect":
        return n("x"), n("y"), n("x") + n("width"), n("y") + n("height")
    if tag == "circle":
        return n("cx") - n("r"), n("cy") - n("r"), n("cx") + n("r"), n("cy") + n("r")
    if tag == "ellipse":
        if min(n("rx"), n("ry")) <= 0:
            raise ValueError("missing ellipse radius")
        return n("cx") - n("rx"), n("cy") - n("ry"), n("cx") + n("rx"), n("cy") + n("ry")
    if tag in ("polygon", "polyline"):
        coords = re.split(r"[\s,]+", node.get("points", "").strip())
        minimum = 6 if tag == "polygon" else 4
        if len(coords) % 2 or not minimum <= len(coords) <= 20000:
            raise ValueError("unsupported point sequence")
        xs, ys = list(map(_num, coords[::2])), list(map(_num, coords[1::2]))
        return min(xs), min(ys), max(xs), max(ys)
    if tag == "path":
        raise ValueError("path geometry needs a renderer")
    if tag == "line":
        return (min(n("x1"), n("x2")), min(n("y1"), n("y2")), max(n("x1"), n("x2")), max(n("y1"), n("y2")))


def inspect_svg(root, width_mm, height_mm, expected_arrows, note):
    x, y, w, h = _viewport(root)
    markers = {
        e.get("id") for e in root.iter() if e.tag.removeprefix(NS) == "marker" and e.get("id") and len(e)
    }
    alerts, boxes = {}, []
    arrows = 0
    if height_mm is not None and abs((width_mm / height_mm) / (w / h) - 1) > 0.02:
        alerts["ASPECT"] = (
            "Print dimensions differ from SVG aspect ratio.",
            "Check for distortion or padding.",
        )
    stack = [(root, 16, "start", "#000000")]
    while stack:
        e, font, anchor, fill = stack.pop()
        tag = e.tag.removeprefix(NS)
        if tag in ("defs", "marker", "title", "desc"):
            continue
        if tag in ("line", "path", "polyline"):
            for attr in ("marker-start", "marker-end"):
                if attr in e.attrib and e.get(attr) != "none":
                    ref = LOCAL_URL.fullmatch(e.get(attr))
                    if ref and ref[1] in markers:
                        arrows += 1
                    else:
                        alerts["ARROW_REFERENCE"] = (
                            "An endpoint marker is unresolved.",
                            "Check each marker ID.",
                        )
        try:
            if (
                "transform" in e.attrib
                or tag == "tspan"
                or "clip-path" in e.attrib
                or tag == "svg"
                and e is not root
                or {"dx", "dy", "rotate", "display", "visibility", "opacity"} & e.attrib.keys()
            ):
                raise ValueError("unsupported layout")
            if "font-size" in e.attrib:
                font = _length(e.get("font-size"))
            anchor, fill = e.get("text-anchor", anchor), e.get("fill", fill)
            box = _bounds(e, font, anchor)
        except ValueError:
            alerts["SVG_PARTIAL"] = (
                "Some SVG positions require a renderer.",
                "Review the rendered export at print size.",
            )
            continue
        if box and (box[0] < x - 0.01 or box[1] < y - 0.01 or box[2] > x + w + 0.01 or box[3] > y + h + 0.01):
            alerts["CLIPPING"] = (
                "A label or shape may extend outside the viewport.",
                "Check its bounds in print.",
            )
        if tag == "text" and box:
            if len(boxes) >= 512:
                alerts["SVG_PARTIAL"] = ("More than 512 labels.", "Review crowded labels manually.")
            else:
                if any(_overlap(box, prev) for prev in boxes):
                    alerts["TEXT_OVERLAP"] = (
                        "Estimated text bounds overlap.",
                        "Separate labels and inspect the export.",
                    )
                boxes.append(box)
            if font * width_mm * 72 / 25.4 / w < 6.99:
                alerts["TEXT_SMALL"] = (
                    "Estimated print type below 7 pt.",
                    "Check final scale against venue requirements.",
                )
            if re.fullmatch(r"#[0-9a-fA-F]{6}", fill) and contrast(fill) < 4.5:
                alerts["LOW_CONTRAST"] = (
                    "Text may be faint on white.",
                    "Check its actual background at print size.",
                )
        stack.extend((c, font, anchor, fill) for c in e)
    if expected_arrows is not None and expected_arrows != arrows:
        alerts["ARROW_COUNT"] = (
            f"Found {arrows} resolved endpoint markers; expected {expected_arrows}.",
            "Check arrowheads and direction against the diagram key.",
        )
    for code, (message, action) in alerts.items():
        note("VISUAL_" + code, message, action)
    return dict(format="svg", width=w, height=h, arrows=arrows, labels_sampled=len(boxes))


def inspect_asset(cfg, data, theme, note):
    width = size(cfg.get("width_mm", theme["width_mm"]), "width_mm")
    height = size(cfg["height_mm"], "height_mm") if "height_mm" in cfg else None
    suffix = cfg["path"].lower()
    if suffix.endswith(".svg"):
        result = inspect_svg(parse_svg(data), width, height, cfg.get("arrows"), note)
    elif suffix.endswith(".png"):
        result = inspect_png(data, note)
        dpi = result["width"] * 25.4 / width
        if height is not None:
            v_dpi = result["height"] * 25.4 / height
            if abs(v_dpi / dpi - 1) > 0.02:
                note(
                    "VISUAL_ASPECT",
                    "Print size differs from PNG aspect ratio.",
                    "Preserve aspect ratio when fitting the image.",
                )
            dpi = min(dpi, v_dpi)
        result["dpi"] = round(dpi, 2)
        if dpi < theme["dpi"] - 0.5:
            note(
                "VISUAL_LOW_DPI",
                f"Effective resolution below target {theme['dpi']} dpi.",
                "Use the higher resolution original or reduce printed size. Do not invent pixels.",
            )
        if "arrows" in cfg:
            note(
                "VISUAL_ARROWS_UNCHECKED",
                "PNG arrows need visual inspection.",
                "Supply a static SVG with explicit endpoint markers.",
            )
    else:
        raise ValueError("inspect supports only .png and .svg")
    result.update(id=cfg["id"], sha256=sha(data), width_mm=width)
    return result
