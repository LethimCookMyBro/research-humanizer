"""CSV-based chart selection, reproducible rendering and read-only visual checks."""

from __future__ import annotations

from collections import Counter
import csv
from datetime import date
from decimal import Decimal
import io
import re
from typing import NamedTuple

from rh3.core import finding, index, integer, obj, relative, sha, string
from rh3.visual_inspect import compare_export, inspect_asset, inspect_svg, parse_svg
from rh3.visual_plot import build_theme, render

CHART_FIELDS = {
    "id",
    "csv",
    "x",
    "y",
    "x_unit",
    "y_unit",
    "group",
    "unit_column",
    "order",
    "kind",
    "goal",
    "caption",
    "svg",
    "plotted_csv",
}
NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?"
EXTREME = re.compile(
    rf"(?:(?:the\s+)?(maximum|minimum|max|min|peak)\b\s*(?:(?:was|is|of)\s+)?"
    rf"|(ค่าสูงสุด|ค่าต่ำสุด|สูงสุด|ต่ำสุด)\s*(?:(?:เท่ากับ|คือ)\s*)?)"
    rf"[:=]?\s*({NUMBER})\s*([^\s.,:;]+)?",
    re.I,
)


class Point(NamedTuple):
    label: str
    x: str | Decimal
    y: Decimal
    group: str


def _text(value, field, limit=120):
    text = string(value, field)
    if len(text) > limit or not text.isprintable() or text.strip() != text:
        raise ValueError(f"{field}: use printable labels without surrounding spaces (max {limit})")
    return text


def _number(text):
    if not re.fullmatch(NUMBER, text) or len(text) > 48:
        raise ValueError("expected a finite decimal (no separators or missing cells)")
    n = Decimal(text)
    if not -100 <= n.adjusted() <= 100 or len(n.as_tuple().digits) > 20:
        raise ValueError("use at most 20 significant digits and a decimal exponent in -100..100")
    return n


def _csv(data, cfg):
    if len(data) > 4 * 1024 * 1024:
        raise ValueError("chart CSV exceeds 4 MiB")
    fields = [cfg[key] for key in ("x", "y", "group", "unit_column") if key in cfg]
    try:
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        if not header or len(set(header)) != len(header) or any(not k.strip() for k in header):
            raise ValueError("chart CSV needs unique nonblank headers")
        if not set(fields).issubset(header):
            raise ValueError("chart column not found in CSV")
        result = []
        for row in reader:
            if len(row) != len(header) or len(result) >= 2000:
                raise ValueError(f"check chart CSV row {reader.line_num}: width or 2000-row limit")
            cells = dict(zip(header, row, strict=True))
            try:
                result.append(tuple(_text(cells[k], k) for k in fields))
            except ValueError as exc:
                raise ValueError(f"chart CSV row {reader.line_num}: {exc}") from exc
    except csv.Error as exc:
        raise ValueError(f"invalid chart CSV: {exc}") from exc
    if not result:
        raise ValueError("empty chart CSV")
    return result


def _points(data, cfg, order):
    rows = _csv(data, cfg)
    dates = all(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", row[0]) for row in rows)
    if order == "auto":
        numeric = all(re.fullmatch(NUMBER, row[0]) for row in rows)
        order = "time" if dates else "numeric" if numeric else "category"
    points, unit_ok = [], True
    for i, row in enumerate(rows, 2):
        label, value, *extra = row
        group = extra[0] if "group" in cfg else cfg["y"]
        if "unit_column" in cfg and extra[-1] != cfg["y_unit"]:
            unit_ok = False
        try:
            x = (
                label
                if order == "category"
                else (
                    Decimal(date.fromisoformat(label).toordinal())
                    if order == "time" and dates
                    else _number(label)
                )
            )
            points.append(Point(label, x, _number(value), group))
        except ValueError as exc:
            raise ValueError(f"chart CSV record {i}: {exc}") from exc
    return points, order, unit_ok


def _choice(cfg, field, options):
    choice = cfg.get(field, "auto")
    if choice not in options:
        raise ValueError(f"chart.{field}: choose one of {', '.join(options)}")
    return choice


def _recommend(cfg, points, order, note):
    goal = _choice(cfg, "goal", ("auto", "exact", "distribution", "association", "comparison", "trend"))
    chosen = _choice(cfg, "kind", ("auto", "line", "bar", "dot", "scatter"))
    repeated = len({(p.group, p.x) for p in points}) != len(points)
    categories = order == "category"
    if goal == "exact":
        best, reason = "table", "Use a table for exact lookup, with units and denominators."
    elif categories or goal == "distribution":
        if repeated or goal == "distribution" or len({p.x for p in points}) > 8:
            best, reason = "dot", "Show individual observations without pooling or implying an order."
        else:
            best, reason = "bar", "Compare one value per category and series from a zero baseline."
    elif (order == "time" or goal == "trend") and not repeated and goal != "association":
        best, reason = "line", "Connect ordered measurements within each series."
    else:
        best, reason = "scatter", "Preserve numeric spacing and individual observations."
    kind = best if chosen == "auto" else chosen
    if (kind in ("scatter", "line") and categories) or (kind in ("bar", "line") and repeated):
        note(
            "VISUAL_KIND_CONFLICT",
            "Requested chart would invent order or conceal repeated values.",
            f"Use {best} or provide a justified independent aggregation.",
            "major",
        )
        kind = None
    elif kind != best:
        note("VISUAL_KIND_REVIEW", f"Consider {best} instead of {kind}.", reason, "suggestion")
    if goal == "trend" and categories:
        note(
            "VISUAL_ORDER_REQUIRED",
            "Categories do not establish a trend.",
            "Supply an ordered numeric or ISO date axis before interpreting a trend.",
        )
    if len(set(points)) != len(points):
        note(
            "VISUAL_COINCIDENT_MARKS",
            "Identical observations will overplot.",
            "Show multiplicities or use a documented distribution plot.",
        )
    return dict(kind=kind, recommendation=best, reason=reason, order=order, rows=len(points))


def _caption(caption, points, unit, note):
    count = 0
    text = re.sub(r"^(?:(?:Fig(?:ure)?\.?|ภาพที่)\s*\d+[a-z]?)[.:]?\s*", "", caption, flags=re.I)
    for sentence in re.split(r"[.!?](?:\s+|$)", text):
        match = EXTREME.fullmatch(sentence.strip())
        if not match:
            continue
        en, th, reported, stated_unit = match.groups()
        minimum = (en or "").lower().startswith("min") or "ต่ำ" in (th or "")
        extreme = (min if minimum else max)(p.y for p in points)
        count += 1
        if stated_unit and stated_unit != unit:
            note(
                "VISUAL_CAPTION_UNIT",
                "Caption and plotted units differ.",
                "Check any conversion and label it explicitly.",
                "major",
            )
        elif _number(reported) != extreme:
            note(
                "VISUAL_CAPTION_VALUE",
                f"Caption gives {reported}; CSV {'minimum' if minimum else 'maximum'} is {extreme}.",
                "Verify the scope, exclusions, units and rounding against the designated CSV.",
                "major",
            )
    if not count:
        note(
            "VISUAL_CAPTION_UNCHECKED",
            "No standalone global maximum or minimum recognized.",
            "Check the caption manually, including subgroup and uncertainty claims.",
        )
    return count


def _source(cfg, read, note):
    obj(cfg, "chart", CHART_FIELDS)
    for k in ("x", "y", "x_unit", "y_unit", "group", "unit_column"):
        if k in cfg or k not in ("group", "unit_column"):
            _text(cfg.get(k), "chart." + k)
    for key in ("csv", "plotted_csv", "svg"):
        if key in cfg or key == "csv":
            relative(cfg.get(key))
    if "caption" in cfg:
        _text(cfg["caption"], "caption", 2000)
    order = _choice(cfg, "order", ("auto", "time", "numeric", "category"))
    raw = read(cfg["csv"])
    points, order, units_ok = _points(raw, cfg, order)
    info = _recommend(cfg, points, order, note)
    info.update(id=cfg["id"], csv_sha256=sha(raw), status="withheld")
    if not units_ok:
        note(
            "VISUAL_UNIT_MISMATCH",
            "Source units do not match the y axis.",
            "Reconcile the source column and y_unit; do not relabel measurements.",
            "critical",
        )
        info["kind"] = None
    elif "caption" in cfg:
        info["caption_checks"] = _caption(cfg["caption"], points, cfg["y_unit"], note)
    if "plotted_csv" in cfg:
        plotted, _, ok = _points(read(cfg["plotted_csv"]), cfg, order)
        reference, export = Counter(points), Counter(plotted)
        info["plotted_match"] = ok and units_ok and reference == export
        if not info["plotted_match"]:
            missing, extra = sum((reference - export).values()), sum((export - reference).values())
            note(
                "VISUAL_PLOTTED_MISMATCH",
                f"Plot data differ by unit or record: {missing} missing, {extra} unexpected.",
                "Trace group, x, y, units and duplicates to a common export.",
                "critical",
            )
    return info, points


def audit(spec, read_bytes):
    """Inspect only designated bytes. Return SVG strings separately for opt-in output."""
    obj(spec, "visual", {"charts", "theme", "inspect"})
    charts = index(spec.get("charts", []), "charts", 32)
    inspections = index(spec.get("inspect", []), "inspect", 32)
    ids = [*charts, *inspections]
    if not ids or len({key.lower() for key in ids}) != len(ids):
        raise ValueError("provide chart or inspection records with unique case-insensitive IDs")
    findings, results, assets, renders = [], [], [], {}

    def at(location):
        def note(code, message, action, severity="review"):
            findings.append(finding(code, severity, location, message, action))

        return note

    pending, units, groups = [], {}, set()
    total = 0
    for key, cfg in charts.items():
        note = at(f"charts.{key}")
        info, points = _source(cfg, read_bytes, note)
        total += len(points)
        if total > 10000:
            raise ValueError("visual: over 10000 chart records")
        for axis in ("x", "y"):
            unit = cfg[axis + "_unit"]
            if units.setdefault(cfg[axis], unit) != unit:
                note(
                    "VISUAL_UNIT_DRIFT",
                    f"Unit for {axis} column differs across figures.",
                    "Check the quantity and document conversions before comparing plots.",
                )
        groups.update(p.group for p in points)
        pending.append((cfg, info, points, note))
        results.append(info)

    theme = build_theme(spec.get("theme", {}), groups, at("visual.theme"))
    for cfg, info, points, note in pending:
        if info["kind"] == "table":
            info["status"] = "table_recommended"
        elif info["kind"]:
            name = f"chart-{cfg['id']}.svg"
            svg = render(cfg, info["kind"], points, theme, note)
            encoded = svg.encode()
            expected = parse_svg(encoded)
            inspect_svg(expected, theme["width_mm"], None, None, note)
            info.update(render_sha256=sha(encoded), render=name, status="rendered")
            renders[name] = svg
            if "svg" in cfg:
                info["svg_match"] = compare_export(expected, parse_svg(read_bytes(cfg["svg"])), note)
        if "svg" in cfg and "svg_match" not in info:
            note(
                "VISUAL_SVG_UNCHECKED",
                "No comparable chart was rendered.",
                "Resolve the selection or source issue before checking this export.",
            )
    for key, item in inspections.items():
        obj(item, "inspect", {"id", "path", "width_mm", "height_mm", "arrows"})
        if "arrows" in item:
            integer(item["arrows"], "arrows", 0, 10000)
        path = relative(item.get("path"))
        assets.append(inspect_asset(item, read_bytes(path), theme, at(f"inspect.{key}")))
    return dict(
        findings=findings,
        charts=results,
        inspections=assets,
        theme=theme,
        renders=renders,
        limits=[
            "CSV checks cover the designated export, not raw provenance, selection or statistics.",
            "Caption checks cover only recognized standalone global extrema, not all prose.",
            "Only this renderer's tagged SVGs can be compared against source rows.",
            "Inspect at final size. Text bounds and pixel detail are estimates, not human or venue approval.",
        ],
    )
