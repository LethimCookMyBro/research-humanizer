"""Small deterministic SVG renderer: one marker per source observation."""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import math
import re
import unicodedata
import xml.etree.ElementTree as ET

from rh3.core import integer, obj, string

PALETTE = ("#17538A", "#A63D10", "#126451", "#733787", "#825805", "#81385C")
MARKERS = ("circle", "square", "diamond", "triangle", "down", "hexagon")
DEFAULT = dict(width_mm=172, height_mm=94, font="Arial", font_size=9, stroke_pt=1.2, dpi=300)
INK = "#192B3B"


def size(value, label, low=1, high=1000):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"{label}: use a number in {low}..{high}")
    return value


def contrast(color):
    """Approximate light/dark separation for a solid sRGB color on white paper."""
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return 1.05 / (0.05 + sum(w * v for w, v in zip((0.2126, 0.7152, 0.0722), linear, strict=True)))


def build_theme(raw, groups, note):
    obj(raw, "theme", {*DEFAULT, "series"})
    theme = {**DEFAULT, **raw}
    size(theme["width_mm"], "width_mm", 60, 500)
    size(theme["height_mm"], "height_mm", 45, 400)
    size(theme["font_size"], "font_size", 4, 24)
    size(theme["stroke_pt"], "stroke_pt", 0.2, 5)
    dpi = integer(theme["dpi"], "dpi", 72, 2400)
    theme["target_px"] = [round(theme[key] * dpi / 25.4) for key in ("width_mm", "height_mm")]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]{0,64}", string(theme["font"], "font")):
        raise ValueError("font: supply one font name, not CSS")
    assigned = {}
    colors, markers = set(), set()
    for name, style in obj(theme.get("series", {}), "theme.series").items():
        if not string(name, "series name").isprintable() or len(name) > 120:
            raise ValueError("invalid series name")
        obj(style, "series style", {"color", "marker"})
        color, marker = string(style.get("color"), "color").upper(), style.get("marker")
        if not re.fullmatch("#[0-9A-F]{6}", color) or marker not in MARKERS:
            raise ValueError("expected #RRGGBB and a supported marker")
        if color in colors or marker in markers:
            note(
                "VISUAL_ENCODING_COLLISION",
                "Series reuse a color or marker.",
                "Choose a distinct color and marker per comparable series.",
                "major",
            )
        if contrast(color) < 3:
            note(
                "VISUAL_LOW_CONTRAST",
                "A series color blends into white.",
                "Use a darker color or an edge and verify the grayscale proof.",
            )
        assigned[name] = dict(color=color, marker=marker)
        colors.add(color)
        markers.add(marker)
    if len(groups | assigned.keys()) > len(PALETTE):
        raise ValueError("one theme supports six distinct series; separate unrelated analyses")
    free_colors = (c for c in PALETTE if c not in colors)
    free_markers = (m for m in MARKERS if m not in markers)
    for name in sorted(groups - assigned.keys()):
        assigned[name] = dict(color=next(free_colors), marker=next(free_markers))
    theme["series"] = assigned
    return theme


def text_width(text, size_pt):
    return size_pt * sum(
        1 if unicodedata.east_asian_width(ch) in "WF" else 0.58
        for ch in text
        if not unicodedata.combining(ch)
    )


def _n(x):
    return f"{x:.4f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def _label(value):
    n = value.normalize()
    if n == 0:
        return "0"
    return format(n, "f") if -3 <= n.adjusted() <= 5 else format(n, "E")


def _ticks(values, zero_base):
    lo, hi = min(values), max(values)
    zero = Decimal(0)
    if zero_base:
        lo, hi = min(lo, zero), max(hi, zero)
    if lo == hi:
        padding = abs(lo) / 10 or Decimal(1)
        lo, hi = lo - padding, hi + padding
    scale = Decimal(10) ** ((hi - lo) / 5).adjusted()
    step = next(k * scale for k in (1, 2, Decimal("2.5"), 5, 10) if k * scale * 5 >= hi - lo)
    first = (lo / step).to_integral_value(rounding=ROUND_FLOOR)
    last = (hi / step).to_integral_value(rounding=ROUND_CEILING)
    return [(first + i) * step for i in range(int(last - first) + 1)]


def _marker(add, x, y, r, style, **attrs):
    shape = style["marker"]
    attrs.update(fill=style["color"], stroke="#FFFFFF", stroke_width=0.65)
    if shape == "circle":
        add("circle", cx=x, cy=y, r=r, **attrs)
    elif shape == "square":
        add("rect", x=x - r, y=y - r, width=2 * r, height=2 * r, **attrs)
    else:
        count = {"diamond": 4, "triangle": 3, "down": 3, "hexagon": 6}[shape]
        radius = r * 1.3 * (-1 if shape == "down" else 1)
        pairs = [
            (x + radius * math.sin(math.tau * i / count), y - radius * math.cos(math.tau * i / count))
            for i in range(count)
        ]
        add("polygon", points=" ".join(f"{_n(a)},{_n(b)}" for a, b in pairs), **attrs)


def render(cfg, kind, points, theme, note):
    width, height = (theme[key] * 72 / 25.4 for key in ("width_mm", "height_mm"))
    size_pt = theme["font_size"]
    weight = theme["stroke_pt"]
    root = ET.Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "data-format": "rh3-chart-v1",
            "role": "img",
            "width": f"{_n(theme['width_mm'])}mm",
            "height": f"{_n(theme['height_mm'])}mm",
            "viewBox": f"0 0 {_n(width)} {_n(height)}",
            "font-family": theme["font"] + ", sans-serif",
            "font-size": _n(size_pt),
        },
    )

    def add(tag, **attrs):
        return ET.SubElement(root, tag, {k.replace("_", "-"): _n(v) for k, v in attrs.items()})

    def label(text, x, y, anchor="middle"):
        add("text", x=x, y=y, text_anchor=anchor, fill=INK).text = text

    def axis(name):
        unit = cfg[name + "_unit"]
        return cfg[name] if unit == "category" else f"{cfg[name]} ({unit})"

    add("title").text = f"{axis('y')} by {axis('x')}"
    add("rect", width=width, height=height, fill="#FFFFFF")
    groups = sorted({p.group for p in points})
    styles = theme["series"]
    r = size_pt * 0.35
    label(axis("y"), size_pt, 1.5 * size_pt, "start")
    top = 3 * size_pt
    if "group" in cfg:
        cursor = 1.5 * size_pt
        for group in groups:
            span = text_width(group, size_pt)
            if cursor + size_pt + span > width - size_pt and cursor > 1.5 * size_pt:
                cursor = 1.5 * size_pt
                top += 1.6 * size_pt
            _marker(add, cursor, top, r, styles[group], data_role="legend")
            label(group, cursor + size_pt, top + 0.35 * size_pt, "start")
            cursor += span + 3 * size_pt
        top += 1.7 * size_pt
    bottom = height - 4.2 * size_pt
    ticks = _ticks([p.y for p in points], kind == "bar")
    labels = {p.x: p.label for p in points}
    discrete = kind in ("dot", "bar") or isinstance(points[0].x, str)
    keys = list(labels) if discrete else sorted(labels)
    margin = max(text_width(labels[k], size_pt) for k in (keys[0], keys[-1])) / 2
    left = max(margin + size_pt, max(text_width(_label(v), size_pt) for v in ticks) + 2 * size_pt)
    right = width - max(1.5 * size_pt, margin + size_pt)
    if right - left < 4 * size_pt or bottom - top < 4 * size_pt:
        raise ValueError("chart labels exceed the print area; shorten labels or increase physical dimensions")

    def y_at(v):
        return bottom - float((v - ticks[0]) / (ticks[-1] - ticks[0])) * (bottom - top)

    for value in ticks:
        y = y_at(value)
        add(
            "line",
            x1=left,
            y1=y,
            x2=right,
            y2=y,
            stroke="#7D8D9A" if value == 0 else "#D9E1E7",
            stroke_width=0.65,
        )
        label(_label(value), left - size_pt, y + 0.35 * size_pt, "end")

    band = (right - left) / len(keys)
    if discrete or len(keys) == 1:
        x_at = {k: left + band * (i + 0.5) for i, k in enumerate(keys)}
    else:
        span = keys[-1] - keys[0]
        x_at = {k: left + (right - left) * float((k - keys[0]) / span) for k in keys}
    prev_end = 0
    for i, key in enumerate(keys):
        half = text_width(labels[key], size_pt) / 2
        if not discrete and 0 < i < len(keys) - 1:
            if x_at[key] - half < prev_end + size_pt or x_at[key] + half + size_pt > right - margin:
                continue
        label(labels[key], x_at[key], bottom + 1.8 * size_pt)
        prev_end = x_at[key] + half
    label(axis("x"), width / 2, height - 0.7 * size_pt)
    slot = 0.76 * band / len(groups)
    if discrete and slot < 2.8 * r:
        note(
            "VISUAL_CROWDED",
            "Category marks may overlap at print size.",
            "Split the panel or use more physical width.",
        )
    positions = {key: i for i, key in enumerate(keys)}
    occupied, has_gap = set(), False
    for j, group in enumerate(groups):
        dx = slot * (j - (len(groups) - 1) / 2) if discrete else 0
        style = styles[group]
        members = [(i, p) for i, p in enumerate(points, 1) if p.group == group]
        if kind == "line":
            members.sort(key=lambda pair: pair[1].x)
            segments = [[]]
            for _, p in members:
                if segments[-1] and positions[p.x] != positions[segments[-1][-1].x] + 1:
                    segments.append([])
                    has_gap = True
                segments[-1].append(p)
            for run in segments:
                if len(run) > 1:
                    path = " ".join(f"{_n(x_at[p.x])},{_n(y_at(p.y))}" for p in run)
                    add(
                        "polyline",
                        points=path,
                        stroke=style["color"],
                        fill="none",
                        stroke_width=weight,
                        data_role="trend",
                        data_series=group,
                    )
        for row, p in members:
            x, y = x_at[p.x] + dx, y_at(p.y)
            occupied.add((round(x / r), round(y / r)))
            if kind == "bar":
                base = y_at(Decimal(0))
                bw = min(slot * 0.88, 4 * size_pt)
                add(
                    "rect",
                    x=x - bw / 2,
                    y=min(base, y),
                    width=bw,
                    height=abs(base - y),
                    fill=style["color"],
                    data_role="bar",
                    data_row=row,
                    data_series=group,
                )
            _marker(add, x, y, r, style, data_role="mark", data_row=row, data_series=group)
    if has_gap:
        note(
            "VISUAL_SERIES_GAPS",
            "Lines were split at unmatched intermediate x values.",
            "Check whether series have different schedules or missing observations.",
        )
    if len(occupied) < len(points):
        note(
            "VISUAL_OVERPLOT",
            "Some observations share nearly the same plot position.",
            "Check overlaps on the final page and disclose multiplicity.",
        )
    return ET.tostring(root, encoding="unicode") + "\n"
