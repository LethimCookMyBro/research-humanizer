"""Synthetic CSV → generated SVG round trips and intentionally faulty exports."""

from pathlib import Path
import json
import struct
import sys
import unittest
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rh3 import visual

ROOT = Path(__file__).resolve().parents[1]

DATA = b"day,arm,delay,unit\n1,B,2,ms\n1,A,1,ms\n2,B,3,ms\n2,A,2,ms\n"
CHART = dict(
    id="trend",
    csv="times.csv",
    x="day",
    y="delay",
    group="arm",
    unit_column="unit",
    x_unit="d",
    y_unit="ms",
    order="time",
)
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">{}</svg>'


def audit(*charts, theme=None, files=None, inspect=None):
    spec = dict(charts=list(charts), inspect=inspect or [], theme=theme or {})
    result = visual.audit(spec, {"times.csv": DATA, **(files or {})}.__getitem__)
    json.dumps(result, allow_nan=False)
    return result


def codes(result):
    return {f["code"] for f in result["findings"]}


def inspect_file(data, path="picture.svg", **config):
    return audit(inspect=[dict(id="one", path=path, **config)], files={path: data})


def png(row, height=32, kind=0, filter_type=0):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    width = len(row) // {0: 1, 2: 3, 6: 4}[kind]
    hdr = struct.pack(">2I5B", width, height, 8, kind, 0, 0, 0)
    data = zlib.compress((bytes([filter_type]) + bytes(row)) * height)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", hdr) + chunk(b"IDAT", data) + chunk(b"IEND", b"")


class ChartTests(unittest.TestCase):
    def test_demo_proves_actual_check_not_generated_pass(self):
        folder = ROOT / "examples/v3"
        spec = json.loads((folder / "visual.json").read_text(encoding="utf-8"))
        report = visual.audit(spec, lambda path: (folder / path).read_bytes())
        self.assertEqual(codes(report), {"VISUAL_CAPTION_VALUE"})
        self.assertIn("3", report["findings"][0]["message"])
        self.assertTrue(report["renders"])
        self.assertTrue(report["inspections"])

    def test_theme_controls_export_and_series_are_consistent_across_input_orders(self):
        theme = {"width_mm": 127, "dpi": 300, "series": {"A": {"color": "#123456", "marker": "square"}}}
        other = dict(CHART, id="replicate", csv="reversed.csv")
        header, *data = DATA.splitlines()
        files = {"reversed.csv": b"\n".join([header, *reversed(data)])}
        result = audit(CHART, other, theme=theme, files=files)
        self.assertEqual(result["theme"]["target_px"][0], 1500)
        self.assertEqual(result["charts"][0]["kind"], "line")
        self.assertEqual(result["theme"], audit(other, CHART, theme=theme, files=files)["theme"])
        self.assertEqual(codes(result), set())
        for svg in result["renders"].values():
            root = ET.fromstring(svg)
            self.assertEqual(root.get("width"), "127mm")
            marks = [e for e in root.iter() if e.get("data-role") == "mark"]
            self.assertEqual(len(marks), 4)
            a = [m for m in marks if m.get("data-series") == "A"]
            self.assertEqual(len(a), 2)
            self.assertTrue(all(m.tag.endswith("rect") and m.get("fill") == "#123456" for m in a))
            self.assertNotIn("<script", svg)
        self.assertEqual(audit(CHART)["renders"], audit(CHART)["renders"])

    def test_unsafe_or_inaccessible_style_not_approved(self):
        style = {"marker": "circle", "color": "#eeeeee"}
        result = audit(CHART, theme={"series": {"A": style, "B": style}})
        self.assertTrue({"VISUAL_ENCODING_COLLISION", "VISUAL_LOW_CONTRAST"} <= codes(result))
        self.assertIn("VISUAL_TEXT_SMALL", codes(audit(CHART, theme={"font_size": 5})))

    def test_choose_graph_for_domain_and_question(self):
        cases = [
            ({}, b"x,y\na,-1\nb,2\n", "bar"),
            ({}, b"x,y\na,2\na,2\nb,4\n", "dot"),
            ({}, b"x,y\n1,1\n2,5\n", "scatter"),
            ({}, b"x,y\n2020-02-28,3\n2020-03-01,4\n", "line"),
            ({"goal": "distribution"}, b"x,y\na,2\nb,3\n", "dot"),
            ({"goal": "exact"}, b"x,y\na,2\nb,3\n", "table"),
        ]
        for config, data, expected in cases:
            with self.subTest(expected=expected):
                item = dict(id="plot", csv="f.csv", x="x", y="y", x_unit="category", y_unit="kg", **config)
                r = audit(item, files={"f.csv": data})
                self.assertEqual(r["charts"][0]["recommendation"], expected)
                self.assertEqual(bool(r["renders"]), expected != "table")
                self.assertTrue(r["charts"][0]["reason"])

    def test_no_connection_of_unordered_categories_or_silent_aggregation(self):
        for item, data in [
            (dict(CHART, kind="line", order="category"), DATA),
            (dict(CHART, kind="bar"), DATA + b"1,A,5,ms\n"),
            (dict(CHART, kind="line"), DATA + b"1,A,5,ms\n"),
        ]:
            with self.subTest(kind=item["kind"]):
                result = audit(item, files={"times.csv": data})
                self.assertIn("VISUAL_KIND_CONFLICT", codes(result))
                self.assertFalse(result["renders"])

    def test_render_checks_numeric_spacing_zero_baseline_and_negative_values(self):
        item = dict(id="p", csv="f.csv", x="x", y="y", x_unit="s", y_unit="V")
        result = audit(item, files={"f.csv": b"x,y\n1,1\n2,3\n5,5\n"})
        marks = [
            e for e in ET.fromstring(result["renders"]["chart-p.svg"]).iter() if e.get("data-role") == "mark"
        ]
        x = [float(m.get("cx")) for m in marks]
        y = [float(m.get("cy")) for m in marks]
        self.assertAlmostEqual((x[2] - x[1]) / (x[1] - x[0]), 3, places=3)
        self.assertGreater(y[0], y[2])
        r = audit(item, files={"f.csv": b"x,y\na,-2\nb,4\n"})
        bars = [e for e in ET.fromstring(r["renders"]["chart-p.svg"]).iter() if e.get("data-role") == "bar"]
        self.assertEqual(len(bars), 2)
        self.assertAlmostEqual(float(bars[1].get("height")), 2 * float(bars[0].get("height")), places=2)
        self.assertAlmostEqual(
            float(bars[0].get("y")), float(bars[1].get("y")) + float(bars[1].get("height")), places=2
        )

    def test_timing_gaps_and_coinciding_series_markers_are_not_hidden(self):
        data = DATA.replace(b"1,A,1,ms", b"1,A,2,ms") + b"3,B,4,ms\n4,A,2,ms\n4,B,5,ms\n"
        result = audit(CHART, files={"times.csv": data})
        self.assertTrue({"VISUAL_OVERPLOT", "VISUAL_SERIES_GAPS"} <= codes(result))
        self.assertEqual(result["charts"][0]["rows"], 7)

    def test_unordered_data_suggests_categories_instead_of_fabricated_trend(self):
        result = audit(dict(CHART, order="category", goal="trend"))
        self.assertEqual(result["charts"][0]["kind"], "bar")
        self.assertIn("VISUAL_ORDER_REQUIRED", codes(result))

    def test_date_axis_uses_actual_intervals_not_row_order(self):
        data = b"day,arm,delay,unit\n2020-03-03,A,2,ms\n2020-02-28,A,3,ms\n2020-02-29,A,4,ms\n"
        r = audit(CHART, files={"times.csv": data})
        svg = ET.fromstring(r["renders"]["chart-trend.svg"])
        xs = [float(e.get("cx")) for e in svg.iter() if e.get("data-role") == "mark"]
        self.assertAlmostEqual((xs[2] - xs[1]) / (xs[1] - xs[0]), 3, places=3)

    def test_zeroed_bar_with_the_same_marker_mentions_changed_attribute(self):
        item = dict(CHART, kind="bar", order="category")
        saved = audit(item)["renders"]["chart-trend.svg"]
        changed = ET.fromstring(saved)
        for bar in changed.iter():
            if bar.get("data-role") == "bar":
                bar.set("height", "0")
        r = audit(dict(item, svg="bars.svg"), files={"bars.svg": ET.tostring(changed)})
        self.assertIn("VISUAL_SVG_MISMATCH", codes(r))
        self.assertIn(
            "height", next(f["message"] for f in r["findings"] if f["code"] == "VISUAL_SVG_MISMATCH")
        )

    def test_declared_unit_conflict_blocks_plot_and_cross_chart_drift_is_reported(self):
        item = dict(CHART, y_unit="s")
        r = audit(CHART, dict(item, id="seconds"))
        self.assertTrue({"VISUAL_UNIT_DRIFT", "VISUAL_UNIT_MISMATCH"} <= codes(r))
        self.assertNotIn("chart-seconds.svg", r["renders"])

    def test_caption_checks_explicit_extrema_not_subgroup_or_other_language_claims(self):
        for caption, expected in [
            ("Fig. 1. The maximum was 30 ms.", {"VISUAL_CAPTION_VALUE"}),
            ("ค่าสูงสุดเท่ากับ 30 ms", {"VISUAL_CAPTION_VALUE"}),
            ("ค่าต่ำสุด 1 ms", set()),
            ("Maximum: 3 ms. The minimum was 1 ms.", set()),
            ("The maximum was 3 s.", {"VISUAL_CAPTION_UNIT"}),
            ("The median was 2 ms.", {"VISUAL_CAPTION_UNCHECKED"}),
            ("The maximum for group A was 2 ms.", {"VISUAL_CAPTION_UNCHECKED"}),
            ("Group A maximum was 2 ms.", {"VISUAL_CAPTION_UNCHECKED"}),
        ]:
            with self.subTest(caption=caption):
                self.assertEqual(codes(audit(dict(CHART, caption=caption))), expected)

    def test_plotted_csv_checks_key_value_assignment_and_duplicate_multiplicity(self):
        item = dict(CHART, plotted_csv="plotted.csv")
        header, *rows = DATA.splitlines()
        for arranged, match in [
            (rows[::-1], True),
            ([*rows, rows[0]], False),
            ([*rows[:-1], rows[0]], False),
            ([b"1,A,2,ms", b"1,B,1,ms", *rows[2:]], False),
        ]:
            report = audit(item, files={"plotted.csv": b"\n".join([header, *arranged])})
            self.assertEqual(report["charts"][0]["plotted_match"], match)
            self.assertEqual("VISUAL_PLOTTED_MISMATCH" in codes(report), not match)

    def test_saved_svg_compared_with_actual_geometry_not_just_metadata_or_counts(self):
        out = audit(CHART)["renders"]["chart-trend.svg"]
        item = dict(CHART, svg="published.svg")

        def check(data):
            return audit(item, files={"published.svg": data.encode()})

        self.assertTrue(check(out)["charts"][0]["svg_match"])
        for category in ("move", "drop", "restyle", "relabel", "extra"):
            with self.subTest(category=category):
                root = ET.fromstring(out)
                mark = next(e for e in root.iter() if e.get("data-role") == "mark")
                if category == "move":
                    mark.set("cy" if mark.tag.endswith("circle") else "y", "100")
                elif category == "drop":
                    next(e for e in root.iter() if mark in e).remove(mark)
                elif category == "restyle":
                    mark.set("fill", "#cc3300")
                elif category == "relabel":
                    next(e for e in root.iter() if e.tag.endswith("text")).text = "Wrong axis"
                else:
                    ET.SubElement(root, "rect", {"x": "0", "width": "100", "height": "180"})
                r = check(ET.tostring(root, encoding="unicode"))
                self.assertFalse(r["charts"][0]["svg_match"])
                self.assertIn("VISUAL_SVG_MISMATCH", codes(r))
        self.assertIn("VISUAL_SVG_UNCHECKED", codes(check(SVG.format('<circle r="9"/>'))))

    def test_chart_label_text_escaped_not_executed(self):
        data = b'day,arm,delay,unit\n1,<script>&,2,ms\n2,<script>&,3,ms\n'
        result = audit(CHART, files={"times.csv": data})
        svg = result["renders"]["chart-trend.svg"]
        self.assertIn("&lt;script&gt;&amp;", svg)
        self.assertNotIn("<script>", svg)

    def test_saved_svg_must_preserve_parentage_and_namespace_not_just_node_order(self):
        saved = audit(CHART)["renders"]["chart-trend.svg"]
        root = ET.fromstring(saved)
        mark = next(e for e in root if e.get("data-role") == "mark")
        parent = list(root)[list(root).index(mark) - 1]
        root.remove(mark)
        parent.append(mark)
        for changed in [ET.tostring(root), saved.replace(' xmlns="http://www.w3.org/2000/svg"', "").encode()]:
            result = audit(dict(CHART, svg="changed.svg"), files={"changed.svg": changed})
            self.assertIn("VISUAL_SVG_MISMATCH", codes(result))
            self.assertFalse(result["charts"][0]["svg_match"])

    def test_invalid_csv_never_partially_drops_rows(self):
        for data in [
            b"",
            DATA + b"1,A,,ms\n",
            DATA + b"1,A,infinity,ms\n",
            DATA + b"1,A,1e99999,ms\n",
            DATA + b"oops,A,3,ms\n",
            DATA + b"1,A,4\n",
            DATA + b"1,A,4,ms,extra\n",
            DATA.replace(b"delay", b"arm"),
            DATA + b'1,A,"2,ms\n',
            b"\xff",
        ]:
            with self.subTest(data=data[:32]), self.assertRaises(ValueError):
                audit(CHART, files={"times.csv": data})

    def test_bad_spec_is_value_error_and_does_not_read_arbitrary_paths(self):
        for change in [
            dict(x=[]),
            dict(y_unit={}),
            dict(id="../a"),
            dict(kind=["line"]),
            dict(group=None),
            dict(order={}),
            dict(goal=True),
            dict(caption=1),
            dict(unknown="value"),
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit({**CHART, **change})
        for theme in [
            {"width_mm": True},
            {"font": "url(http://example.invalid)"},
            {"font_size": None},
            {"dpi": -1},
            {"series": {"A": {"color": "red", "marker": []}}},
        ]:
            with self.subTest(theme=theme), self.assertRaises(ValueError):
                audit(CHART, theme=theme)
        for pair in [(CHART, CHART), (CHART, dict(CHART, id="Trend"))]:
            with self.assertRaises(ValueError):
                audit(*pair)
        with self.assertRaises(ValueError):
            audit()


class InspectionTests(unittest.TestCase):
    def test_svg_shape_edges_are_not_silently_ignored(self):
        for shape in (
            '<ellipse cx="350" cy="22" rx="9" ry="4"/>',
            '<polygon points="20 10 300,21 322,31"/>',
            '<polyline points="0,1 99,2 -4,2"/>',
        ):
            with self.subTest(shape=shape):
                self.assertIn("VISUAL_CLIPPING", codes(inspect_file(SVG.format(shape).encode())))
        for shape in ('<polygon points="1 2 3"/>', '<path d="M0,0 C0,10 -80,40 99,20"/>'):
            with self.subTest(shape=shape):
                self.assertIn("VISUAL_SVG_PARTIAL", codes(inspect_file(SVG.format(shape).encode())))

    def test_svg_detects_approximate_text_overlap_clipping_contrast_and_small_type(self):
        raw = SVG.format(
            '<text x="2" y="30" fill="#eeeeee" font-size="4">First</text>'
            '<text x="2" y="30">Second</text><text x="319" y="18">Lost</text>'
        )
        report = inspect_file(raw.encode(), width_mm=60)
        self.assertTrue(
            {"VISUAL_TEXT_OVERLAP", "VISUAL_CLIPPING", "VISUAL_LOW_CONTRAST", "VISUAL_TEXT_SMALL"}
            <= codes(report)
        )

    def test_svg_arrow_endpoint_reference_and_count(self):
        defs = '<defs><marker id="flow"><path d="M 0 0 L 5 2 L 0 4 z"/></marker></defs>'
        edge = '<line x1="40" y1="30" x2="60" y2="60" marker-end="url(#flow)"/>'
        ok = inspect_file(SVG.format(defs + edge).encode(), arrows=1)
        self.assertEqual(ok["inspections"][0]["arrows"], 1)
        self.assertNotIn("VISUAL_ARROW_COUNT", codes(ok))
        bad = inspect_file(SVG.format(edge).encode(), arrows=1)
        self.assertTrue({"VISUAL_ARROW_REFERENCE", "VISUAL_ARROW_COUNT"} <= codes(bad))
        empty = inspect_file(SVG.format('<defs><marker id="flow"/></defs>' + edge).encode(), arrows=1)
        self.assertIn("VISUAL_ARROW_REFERENCE", codes(empty))

    def test_svg_transforms_report_incomplete_not_false_pass_or_fabricated_position(self):
        raw = SVG.format('<text x="1000" y="1000" transform="translate(-950 -970)">Center</text>')
        r = inspect_file(raw.encode())
        self.assertIn("VISUAL_SVG_PARTIAL", codes(r))
        self.assertNotIn("VISUAL_CLIPPING", codes(r))

    def test_untrusted_svg_dtd_active_content_external_urls_and_nesting_rejected(self):
        for raw in [
            '<!DOCTYPE svg [<!ENTITY a "abc">]>' + SVG.format("&a;"),
            SVG.format('<image href="https://example.invalid/"/>'),
            SVG.format('<script>alert(1)</script>'),
            SVG.format('<text onclick="x()">hi</text>'),
            SVG.format('<path fill="url(https://example.invalid/)"/>'),
            SVG.format("<g>" * 50 + "</g>" * 50),
            "<svg><g></svg>",
        ]:
            with self.subTest(raw=raw[:90]), self.assertRaises(ValueError):
                inspect_file(raw.encode())

    def test_png_physical_size_blur_and_contrast_from_pixels(self):
        good = inspect_file(png([0, 255] * 128), "asset.png", width_mm=12.7)
        self.assertEqual(good["inspections"][0]["dpi"], 512)
        self.assertNotIn("VISUAL_LOW_DPI", codes(good))
        self.assertNotIn("VISUAL_SOFT_EDGES", codes(good))
        soft = inspect_file(png(range(256)), "asset.png", width_mm=100, height_mm=55)
        self.assertTrue({"VISUAL_LOW_DPI", "VISUAL_ASPECT", "VISUAL_SOFT_EDGES"} <= codes(soft))
        for pixels, kind in [([125] * 32, 0), ([121, 120, 123] * 32, 2), ([0, 0, 0, 0] * 32, 6)]:
            with self.subTest(kind=kind):
                low = inspect_file(png(pixels, kind=kind), "asset.png")
                self.assertIn("VISUAL_LOW_CONTRAST", codes(low))

    def test_png_corruption_and_bad_files_do_not_pass(self):
        valid = png([1, 2, 3])
        for data in [
            b"<svg/>",
            valid[:-4],
            valid + b"payload",
            valid[:-1] + b"A",
            png([1, 2, 3], filter_type=8),
        ]:
            with self.subTest(data=data[:12]), self.assertRaises(ValueError):
                inspect_file(data, "a.png")
        with self.assertRaises(ValueError):
            inspect_file(b"whatever", "a.jpg")

    def test_scanline_filters_reconstruct_expected_pixel_range(self):
        for kind, filtered in [
            (0, [10, 30, 50, 70]),
            (1, [10, 20, 20, 20]),
            (2, [10, 30, 50, 70]),
            (3, [10, 25, 35, 45]),
            (4, [10, 20, 20, 20]),
        ]:
            with self.subTest(kind=kind):
                pic = png(filtered, height=1, filter_type=kind)
                result = inspect_file(pic, "f.png")["inspections"][0]
                self.assertEqual(result["tone_range"], 60)

    def test_png_size_limit_explicit_and_wrong_inflated_length_rejected(self):
        def header(w, h):
            raw = png([0, 1] * 512, 2)
            crc_input = raw[12:16] + struct.pack(">II", w, h) + raw[24:29]
            return raw[:12] + crc_input + struct.pack(">I", zlib.crc32(crc_input)) + raw[33:]

        self.assertIn("VISUAL_PIXELS_UNCHECKED", codes(inspect_file(header(5000, 6000), "large.png")))
        with self.assertRaises(ValueError):
            inspect_file(header(1, 2), "small.png")
