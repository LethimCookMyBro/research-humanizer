"""End-to-end synthetic checks through the public v3 quant API."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rh3 import quant

ROOT = Path(__file__).resolve().parents[1]


def no_files(path):
    raise AssertionError(f"unexpected file request: {path}")


def run(*checks, read_bytes=no_files, **section):
    result = quant.audit({"checks": list(checks), **section}, read_bytes)
    json.dumps(result, allow_nan=False)
    return result


def codes(result):
    return {x["code"] for x in result["findings"]}


class NumericalAudit(unittest.TestCase):
    def test_direction_from_declared_checks_uses_unrounded_values(self):
        a = dict(id="north", op="percent", values=["ok"] * 3 + ["no"] * 7, equals="ok")
        b = dict(id="south", op="percent", numerator=2, denominator=4)
        item = dict(id="yield", left="north", right="south", direction="higher")
        self.assertFalse(codes(run(a, b, comparisons=[dict(item, basis="count")])))
        self.assertIn("COMPARISON_DIRECTION", codes(run(a, b, comparisons=[dict(item, basis="proportion")])))
        rate = dict(item, basis="rate", exposure_unit="machine hours")
        a = dict(id="north", op="ratio", numerator=3, denominator="2.99999999999999999", decimals=2)
        b = dict(id="south", op="ratio", numerator=1, denominator=1)
        self.assertFalse(codes(run(a, b, comparisons=[rate])))
        self.assertIn("COMPARISON_UNRESOLVED", codes(run(a, dict(b, denominator=0), comparisons=[rate])))
        for bad in (dict(rate, right="north"), dict(rate, left="unknown"), dict(item, basis="rate")):
            with self.assertRaises(ValueError):
                run(a, b, comparisons=[bad])

    def test_declared_contrast_distinguishes_ratio_and_difference(self):
        base = dict(
            id="cost",
            estimate=1.1,
            ci=[0.9, 1.2],
            confidence=0.95,
            significant=True,
            alpha=0.05,
            matched_two_sided=True,
        )
        for measure, expected in (("ratio", {"CONTRAST_CI"}), ("difference", set())):
            self.assertEqual(codes(run(contrasts=[dict(base, measure=measure)])), expected)
        for changes in (
            dict(ci=[1, 1.2]),
            dict(ci=[1.1, 1.1]),
            dict(confidence=0.90),
            dict(matched_two_sided=False),
        ):
            result = run(contrasts=[dict(base, measure="ratio", **changes)])
            self.assertEqual(codes(result), {"CONTRAST_UNRESOLVED"})
        result = run(contrasts=[dict(base, measure="difference", p=0.23)])
        self.assertIn("CONTRAST_P", codes(result))
        self.assertIn("CONTRAST_DISAGREE", codes(result))

    def test_invalid_contrast_never_becomes_a_pass(self):
        base = dict(
            id="life",
            measure="ratio",
            estimate=0.8,
            ci=[0.6, 0.9],
            alpha=0.05,
            confidence=0.95,
            significant=True,
            matched_two_sided=True,
        )
        for changes in (
            dict(ci=[2, 1]),
            dict(estimate=-1),
            dict(ci=[0, 1]),
            dict(p=1.1),
            dict(significant="true"),
            dict(alpha=0),
            dict(measure="unknown"),
        ):
            with self.assertRaises(ValueError):
                run(contrasts=[{**base, **changes}])
        self.assertEqual(codes(run(contrasts=[dict(base, estimate=0.94)])), {"CONTRAST_ESTIMATE"})

    def test_empty_quant_does_not_claim_to_have_checked_numbers(self):
        with self.assertRaisesRegex(ValueError, 'empty quant'):
            run()
        self.assertIn('EQUATION_REFERENCE', codes(run(references=['orphan'])))

    def test_exact_scaling_before_rounding_a_repeating_mean(self):
        for values, expected in (([1, 1, 2], 80), ([1, 1, '2.00075'], 80.02), ([-1, -1, '-2.00075'], -80.02)):
            row = dict(id='a', op='mean', values=values, unit='min', report_unit='s', reported=expected)
            if expected != 80:
                row['decimals'] = 2
            with self.subTest(values=values):
                result = run(row)['results'][0]
                self.assertEqual(result['rounded'], expected)
                self.assertEqual(result['status'], 'match')

    def test_absolute_change_in_a_percentage_requires_an_explicit_interpretation(self):
        for options in (dict(unit='%'), dict(report_unit='%'), dict(unit='pp')):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, 'pp_change'):
                run(dict(id='share', op='change', before=40, after=50, reported=10, **options))

    def test_csv_example_recomputes_and_flags_wrong_claim(self):
        folder = ROOT / "examples/v3"
        spec = json.loads((folder / "quant.json").read_text(encoding="utf-8"))
        result = quant.audit(spec, lambda path: (folder / path).read_bytes())
        self.assertEqual(codes(result), {"NUMBER_MISMATCH"})
        self.assertEqual(result["findings"][0]["location"], "checks.success")
        self.assertEqual(result["results"][0]["computed"], 75)
        self.assertEqual(result["results"][0]["denominator"], 4)
        self.assertEqual(result["results"][1]["computed"], 1.25)
        self.assertEqual(result["equations"][0]["vectors"][0]["computed"], 5)
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_sample_stats_and_confidence_interval(self):
        values = [1, 2, 3]
        stats = {
            "count": 3,
            "sum": 6,
            "mean": 2,
            "median": 2,
            "sd": 1,
            "sd_population": 0.8165,
            "ci_normal": [0.8684, 3.1316],
        }
        audit = run(
            *[dict(id=op, op=op, values=values, reported=value, decimals=4) for op, value in stats.items()]
        )
        self.assertEqual(audit["findings"], [])
        self.assertEqual([entry["rounded"] for entry in audit["results"]], list(stats.values()))
        self.assertAlmostEqual(audit["results"][-1]["computed"][1], 3.131585734)
        self.assertEqual(audit["results"][-1]["confidence"], 0.95)
        self.assertIn(
            "NUMBER_MISMATCH",
            codes(
                run(
                    dict(
                        id="a",
                        op="ci_normal",
                        values=values,
                        confidence=0.90,
                        reported=[0.8684, 3.1316],
                        decimals=4,
                    )
                )
            ),
        )

    def test_percentage_change_and_table_totals_are_distinct(self):
        result = run(
            dict(id="p", op="percent", numerator=2, denominator=3, reported=66.7, decimals=1),
            dict(id="r", op="ratio", numerator=3, denominator=2, reported=1.5),
            dict(id="a", op="pp_change", before=40, after=50, reported=10),
            dict(id="b", op="relative_change", before=40, after=50, reported=25),
            dict(id="c", op="percent_total", values=[33.3] * 3, abs_tol=0.1),
            dict(id="d", op="percent_total", values=[40, 50]),
        )
        self.assertEqual([row["computed"] for row in result["results"]][1:], [1.5, 10, 25, 99.9, 90])
        self.assertEqual([f["location"] for f in result["findings"]], ["checks.d"])

    def test_rounding_conversion_and_precision_are_explicit(self):
        result = run(
            dict(id="a", op="mean", values=[2.67, 2.68], decimals=2, reported=2.68),
            dict(id="b", op="sum", values=[36], unit="km/h", report_unit="m/s", reported=10),
            dict(id="c", op="sum", values=[0.1, 0.2], reported=0.3),
            dict(id="d", op="sum", values=[1], unit="s", report_unit="kg", reported=1),
        )
        self.assertEqual([r["status"] for r in result["results"]], ["match"] * 3 + ["not_checked"])
        self.assertEqual(result["results"][0]["computed"], 2.675)
        self.assertEqual(codes(result), {"UNIT_MISMATCH"})

    def test_counts_distinct_ids_separately_from_rows_and_preserves_small_remainder(self):
        data = ["a", "a", "b"]
        result = run(
            dict(id="ids", op="distinct_count", values=data, reported=2),
            dict(id="rows", op="count", values=data, reported=3),
            dict(id="sum", op="sum", values=["1e99", "0.001", "-1e99"], reported=0.001),
        )
        self.assertEqual(result["findings"], [])
        self.assertEqual([r["computed"] for r in result["results"]], [2, 3, 0.001])

    def test_csv_bom_quoted_values_filter_and_missing_denominator(self):
        csv = '\ufeffgroup,result\r\n"1,2",ok\r\n"1,2",\r\n3,fail\r\n'.encode()
        result = run(
            dict(
                id="a",
                op="percent",
                csv="test.csv",
                column="result",
                where={"group": "1,2"},
                equals="ok",
                missing="omit",
                reported=100,
            ),
            read_bytes=lambda _: csv,
        )
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["results"][0]["denominator"], 1)
        self.assertEqual(result["results"][0]["missing_count"], 1)

    def test_thai_decimal_cells_and_coverage(self):
        result = run(
            dict(id="mean", op="mean", values=["๑.๕", "๒.๕"], reported="๒"),
            dict(id="p", op="ratio", numerator=1, denominator=0),
            dict(id="n", op="count", values=["คนแรก", "คนที่สอง"]),
        )
        self.assertEqual(result["results"][0]["computed"], 2)
        self.assertEqual(result["coverage"]["matched"], 1)
        self.assertEqual(result["coverage"]["computed_only"], 1)
        self.assertEqual(result["coverage"]["not_checked"], 1)

    def test_missing_inputs_are_not_treated_as_successes_or_zero(self):
        data = [1, "", None, 3]
        result = run(
            dict(id="a", op="sum", values=data),
            dict(id="b", op="mean", values=data, missing="omit"),
            dict(id="c", op="sd", values=[1]),
            dict(id="d", op="mean", values=[]),
            dict(id="e", op="count", values=["a", "a", "b"]),
        )
        self.assertEqual(codes(result), {"NUMBER_MISSING", "INSUFFICIENT_DATA"})
        self.assertEqual([r["computed"] for r in result["results"]], [None, 2, None, None, 3])
        self.assertEqual(result["results"][1]["missing_count"], 2)
        self.assertEqual(result["results"][1]["status"], "computed")

    def test_invalid_denominators_and_impossible_percentage(self):
        result = run(
            dict(id="p", op="percent", numerator=4, denominator=0),
            dict(id="r", op="relative_change", before=0, after=2),
            dict(id="s", op="percent", numerator=3, denominator=2),
            dict(id="t", op="percent", values=[], equals="yes"),
        )
        self.assertEqual(codes(result), {"ZERO_DENOMINATOR", "PERCENT_RANGE"})
        self.assertTrue(all(x["status"] == "not_checked" for x in result["results"]))

    def test_malformed_csv_and_spec_fail_closed(self):
        for data in (b"x,x\n1,2\n", b"y\n2\n", b"x\n1,2\n", b"x\n1\nbad\n", b"x\n\xff\n", b'x\n"bad\n', b""):
            with self.subTest(data=data), self.assertRaises(ValueError):
                run(dict(id="x", op="sum", csv="data.csv", column="x"), read_bytes=lambda _: data)
        for changes in (
            {"values": "1"},
            {"values": [True]},
            {"values": ["1e9999"]},
            {"abs_tol": -1},
            {"reported": float("inf")},
            {"decimals": True},
            {"where": {}},
            {"op": {}},
            {"value": []},
            {"missing": []},
            {"unit": []},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run({"id": "m", "op": "sum", "values": [3], **changes})

    def test_reverse_percent_and_majority_language(self):
        for line in ('75% (3 of 10 participants)', '75% (3 จาก 10 คน)'):
            self.assertEqual(quant.check_text(line)[0]['code'], 'PROSE_PERCENT')
        for line in (
            '30% (3 of 10)',
            '95% (3 of 10, adjusted)',
            '≤ 75% (3 of 10)',
            'Most people succeeded: 3 of 4 participants (75%).',
            'Most people enrolled. Only 2 of 4 participants (50%) finished.',
        ):
            self.assertFalse(quant.check_text(line))
        for line in (
            'Most participants succeeded: 2 of 4 participants (50%).',
            'ผู้เข้าร่วมส่วนใหญ่ 2 จาก 4 คน คิดเป็น 50%',
        ):
            self.assertIn('PROSE_MAJORITY', {f['code'] for f in quant.check_text(line)})

    def test_majority_is_local_and_uses_counts(self):
        for line in (
            "A majority of samples passed: 2 of 4 (50%).",
            "Most trials failed: 25% (1 of 4).",
            "ตัวอย่างส่วนใหญ่ผ่าน: 2 จาก 4 (50%)",
            "ผู้ป่วยส่วนใหญ่หาย 1 จาก 4 ราย คิดเป็น 25%",
        ):
            with self.subTest(line=line):
                self.assertEqual([f["code"] for f in quant.check_text(line)], ["PROSE_MAJORITY"])
        for line in (
            "Most people agreed, but 2 of 4 (50%) withdrew.",
            "Most patients recovered while 1 of 4 (25%) withdrew.",
            "ผู้เข้าร่วมส่วนใหญ่เห็นด้วยแต่ 2 จาก 4 คน คิดเป็น 50% ถอนตัว",
            "Not a majority of samples passed: 2 of 4 (50%).",
            "ไม่ใช่กลุ่มตัวอย่างส่วนใหญ่: 2 จาก 4 (50%)",
            "At most participants completed 2 of 4 (50%) tasks.",
            "Most people agreed: 50%.",
            "Most people agreed: 101 of 201 (50%).",
        ):
            with self.subTest(line=line):
                self.assertFalse(quant.check_text(line))
        findings = quant.check_text("Most people agreed but 2 of 4 (60%) withdrew.")
        self.assertEqual([f["code"] for f in findings], ["PROSE_PERCENT"])

    def test_text_has_explicit_context_and_rounding(self):
        findings = quant.check_text(
            "8 จาก 20 คน คิดเป็น 60%\n8 of 20 (60%)\n๒ จาก ๓ คน คิดเป็น ๖๖.๗%\n2 out of 3 participants (67%)"
        )
        self.assertEqual([item["code"] for item in findings], ["PROSE_PERCENT"] * 2)
        self.assertIn("40", findings[0]["message"])
        self.assertNotEqual(findings[0]["location"], findings[1]["location"])
        self.assertFalse(
            quant.check_text(
                "3.8 of 20 (60%); 3–8 of 20 (60%); 8 of 20 (95% CI); "
                "8 of 20. The result was 60%; 1,008 of 2016 (50%)."
            )
        )
        self.assertEqual(quant.check_text("1 of 0 (0%)")[0]["code"], "ZERO_DENOMINATOR")


class EquationAudit(unittest.TestCase):
    symbols = {
        "a": {"unit": "m", "definition": "distance"},
        "b": {"unit": "s", "definition": "duration"},
        "v": {"unit": "m/s", "definition": "mean speed"},
    }
    speed = {"id": "speed", "number": "1", "lhs": "v", "rhs": "a / b"}

    def test_registry_and_references(self):
        result = run(
            symbols={**self.symbols, "x": {"unit": "1"}},
            equations=[self.speed, {**self.speed, "id": "other", "rhs": "a / t"}],
            references=["3"],
        )
        self.assertTrue(
            {
                "SYMBOL_UNDEFINED",
                "SYMBOL_UNUSED",
                "SYMBOL_DEFINITION",
                "EQUATION_DUPLICATE",
                "EQUATION_UNUSED",
                "EQUATION_REFERENCE",
            }
            <= codes(result)
        )
        self.assertIn("other", result["symbols"]["t"]["used_by"])
        self.assertEqual(result["equations"][1]["dimensions"], "not_checked")

    def test_dimensions_domain_and_justifications(self):
        eq = {
            **self.speed,
            "rhs": "a + b",
            "implementation": "b + a",
            "proof_steps": [{"claim": "therefore v is constant"}],
        }
        result = run(symbols=self.symbols, equations=[eq], references=[1])
        self.assertIn("EQUATION_DIMENSION", codes(result))
        self.assertIn("PROOF_REASON", codes(result))
        self.assertIn("EQUATION_BOUNDARY", codes(result))
        self.assertEqual(result["equations"][0]["dimensions"], "mismatch")
        self.assertIn("EQUATION_DOMAIN", codes(run(symbols=self.symbols, equations=[self.speed])))

    def test_counterexample_and_unexpected_zero(self):
        eq = {
            **self.speed,
            "implementation": "b / a",
            "vectors": [
                {"inputs": {"a": 6, "b": 2}, "expected": 3},
                {"inputs": {"a": 4, "b": 0}, "boundary": True},
            ],
        }
        result = run(symbols=self.symbols, equations=[eq], references=["1"])
        self.assertTrue({"EQUATION_VECTOR", "EQUATION_ZERO", "EQUATION_DIMENSION"} <= codes(result))
        self.assertEqual(result["equations"][0]["vectors"][0]["computed"], 3)
        self.assertEqual(result["equations"][0]["vectors"][1]["status"], "mismatch")

    def test_polynomial_comparison_is_independent_of_sampling(self):
        reg = {sym: {"unit": "1", "definition": sym} for sym in "xy"}
        eq = {
            "id": "f",
            "number": 1,
            "lhs": "y",
            "rhs": "(x + 1)**2",
            "vectors": [{"inputs": {"x": 0}, "boundary": True, "expected": 1}],
        }
        for impl, comparison in [("x*x + 2*x + 1", "same_polynomial"), ("x*x + 1", "different_polynomial")]:
            result = run(symbols=reg, equations=[{**eq, "implementation": impl}], references=[1])
            self.assertEqual(result["equations"][0]["comparison"], comparison)
            self.assertEqual("EQUATION_IMPLEMENTATION" in codes(result), comparison == "different_polynomial")

    def test_zero_denominator_scale_review_and_incomplete_vectors(self):
        result = run(
            symbols={**self.symbols, "b": {"unit": "ms", "definition": "duration"}},
            equations=[{**self.speed, "rhs": "a / (b - b)"}],
            references=[1],
        )
        self.assertTrue({"EQUATION_ZERO", "EQUATION_SCALE"} <= codes(result))
        with self.assertRaises(ValueError):
            run(equations=[{**self.speed, "vectors": [{"inputs": {"a": 1}}]}])
        with self.assertRaises(ValueError):
            run(equations=[self.speed, self.speed])

    def test_non_latin_symbol_and_absent_ordinary_case(self):
        eq = {
            "id": "quadratic",
            "number": 2,
            "lhs": "y",
            "rhs": "β**2",
            "vectors": [{"inputs": {"β": 0}, "boundary": True, "expected": 0}],
        }
        result = run(
            equations=[eq],
            references=["2"],
            symbols={
                "β": {"definition": "coefficient", "unit": "1"},
                "y": {"definition": "squared coefficient", "unit": "1"},
            },
        )
        self.assertEqual(codes(result), {"EQUATION_NORMAL"})
        self.assertEqual(result["coverage"]["boundary_vectors"], 1)

    def test_compare_confined_python_source_without_importing_it(self):
        source = (
            b"raise AssertionError('must not execute')\n\ndef speed(a: float, b: float):\n    return a * b\n"
        )
        eq = {
            **self.speed,
            "domain": "b > 0",
            "implementation": {"file": "model.py", "function": "speed"},
            "vectors": [
                {"inputs": {"a": 6, "b": 2}, "expected": 3},
                {"inputs": {"a": 0, "b": 2}, "expected": 0, "boundary": True},
            ],
        }
        result = run(
            read_bytes={"model.py": source}.__getitem__, symbols=self.symbols, equations=[eq], references=[1]
        )
        self.assertTrue({"EQUATION_DIMENSION", "EQUATION_VECTOR"} <= codes(result))
        row = result["equations"][0]
        self.assertEqual(row["implementation_source"]["line"], 4)
        self.assertEqual(row["vectors"][0]["implementation"], 12)
        self.assertEqual(row["vectors"][0]["computed"], 3)

    def test_reject_ambiguous_source_and_non_scalar_functions(self):
        eq = {**self.speed, "implementation": {"file": "model.py", "function": "speed"}}
        for text in (
            b"",
            b"def speed(a): return a + GLOBAL",
            b"def speed(a): return func(a)",
            b"def speed(a): return 1\ndef speed(a): return 2",
            b"def speed(a): return",
            b"@decorator\ndef speed(a): return a",
            b"def speed(a):\n    x = a\n    return x",
            b"def speed(a=1): return a",
            b"x" * 65537,
        ):
            with self.subTest(size=len(text)), self.assertRaises(ValueError):
                run(equations=[eq], read_bytes=lambda _: text)

    def test_untrusted_input_never_runs_code(self):
        for rhs in (
            "a.__class__",
            "abs(a)",
            "a[0]",
            "[a]",
            "a^4",
            "a**b",
            "a**999",
            "a // b",
            "0x1",
            "a # comment",
            "a := 2",
            "a+" * 400 + "a",
            None,
        ):
            with self.subTest(rhs=rhs), self.assertRaises(ValueError):
                run(equations=[{**self.speed, "rhs": rhs}])
        with self.assertRaises(ValueError):
            run(equations=[{**self.speed, "implementation": "print(1)"}])


if __name__ == "__main__":
    unittest.main()
