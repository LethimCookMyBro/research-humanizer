"""Synthetic benchmark contract. Nothing here is a human quality assessment."""

import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rh3 import benchmark

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return json.loads((ROOT / f"examples/v3/{name}.json").read_text(encoding="utf-8"))


def study():
    spec = {
        "synthetic": True,
        "cases": [
            {
                "id": f"private{i}",
                "input": f"source {i}",
                "outputs": {"baseline": f"first {i}", "v2.5": f"second {i}", "v3": f"third {i}"},
            }
            for i in range(3)
        ],
    }
    package = benchmark.prepare(spec, seed=7)
    return spec, package["blind"], package["key"]


def balanced_form(blind):
    data = benchmark.rating_form(blind)
    for row in data["raters"][0]["ratings"]:
        row["scores"] = dict.fromkeys(blind["dimensions"], 3)
        row["critical_errors"] = []
    data["raters"].append(copy.deepcopy(data["raters"][0]))
    data["raters"][1]["id"] = "second_rater"
    return data


class BenchmarkPreparation(unittest.TestCase):
    def test_randomized_opaque_ids_without_source_labels(self):
        spec, blind, key = study()
        self.assertEqual(set(benchmark.prepare(spec)), {"blind", "key"})
        self.assertEqual(benchmark.prepare(spec, seed=7), {"blind": blind, "key": key})
        self.assertNotEqual(
            benchmark.prepare(spec)["blind"]["study"], benchmark.prepare(spec)["blind"]["study"]
        )
        for hidden in ("private0", "baseline", "v2.5", "v3"):
            self.assertNotIn(hidden, json.dumps(blind))
        self.assertEqual(len(blind["dimensions"]), 10)
        ids = set()
        orders = set()
        for case in blind["cases"]:
            ids.add(case["id"])
            self.assertEqual(len(case["candidates"]), 3)
            ids.update(c["id"] for c in case["candidates"])
            orders.add(tuple(c["text"].split()[0] for c in case["candidates"]))
        self.assertEqual(len(ids), 12)
        self.assertTrue(all(len(item) == 32 for item in ids))
        self.assertGreater(len(orders), 1)

    def test_source_lock_binds_exact_bytes_and_assignments(self):
        spec, blind, key = study()
        form = balanced_form(blind)
        for changed in ("input", "output", "key", "study"):
            b, k, r = copy.deepcopy((blind, key, form))
            if changed == "input":
                b["cases"][0]["input"] += " "
            elif changed == "output":
                b["cases"][0]["candidates"][0]["text"] += "!"
            elif changed == "key":
                k["salt"] += "0"
            else:
                r["study"] = "stale"
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                benchmark.score(b, k, r)
        spec["cases"][0]["outputs"]["v3"] += "!"
        replacement = benchmark.prepare(spec, seed=7)
        with self.assertRaises(ValueError):
            benchmark.score(replacement["blind"], replacement["key"], form)

    def test_rejects_incomplete_variants_and_live_seed(self):
        spec, _, _ = study()
        with self.assertRaises(ValueError):
            benchmark.prepare({**spec, "synthetic": False}, seed=7)
        with self.assertRaises(ValueError):
            benchmark.prepare({"cases": [], "synthetic": True})
        del spec["cases"][0]["outputs"]["v2.5"]
        with self.assertRaises(ValueError):
            benchmark.prepare(spec)


class BenchmarkScoring(unittest.TestCase):
    def test_locked_fixture_is_synthetic_and_critical_is_separate(self):
        package = benchmark.prepare(example("benchmark"), seed=42)
        report = benchmark.score(package["blind"], package["key"], example("benchmark-ratings"))
        self.assertTrue(report["synthetic"])
        self.assertTrue(report["coverage"]["complete"])
        self.assertEqual(report["coverage"]["raters"], 2)
        self.assertEqual(report["coverage"]["completed"], 6)
        self.assertEqual(report["methods"]["v3"]["critical_errors"]["flagged"], 2)
        pair = next(row for row in report["pairwise"] if row["left"] == "baseline" and row["right"] == "v3")
        self.assertEqual(pair["critical"]["left_wins"], 2)
        self.assertEqual(pair["prose"]["right_wins"], 2)
        self.assertNotIn("winner", report)

    def test_matched_ties_and_no_source_text_in_summary(self):
        _, b, k = study()
        report = benchmark.score(b, k, balanced_form(b))
        self.assertEqual(len(report["pairwise"]), 3)
        for pair in report["pairwise"]:
            self.assertEqual(pair["critical"]["ties"], 6)
            self.assertEqual(pair["dimensions"]["readability"]["ties"], 6)
        self.assertEqual(report["methods"]["v2.5"]["dimensions"]["terminology"]["mean"], 3)
        self.assertEqual(report["coverage"]["scored_cells"], 180)
        self.assertEqual(report["findings"], [])
        self.assertNotIn("source 0", json.dumps(report, allow_nan=False))

    def test_blank_form_and_partial_blocks_are_not_complete(self):
        _, b, k = study()
        result = benchmark.score(b, k, benchmark.rating_form(b))
        self.assertFalse(result["coverage"]["complete"])
        self.assertTrue(result["findings"])
        self.assertEqual(result["coverage"]["completed"], 0)
        self.assertEqual(result["coverage"]["missing_cells"], 180)
        self.assertEqual(result["methods"]["baseline"]["critical_errors"]["assessed"], 0)
        form = balanced_form(b)
        form["raters"][0]["ratings"].pop()
        result = benchmark.score(b, k, form)
        self.assertEqual(result["coverage"]["completed"], 17)
        self.assertEqual(result["coverage"]["complete_blocks"], 5)
        self.assertTrue(all(pair["prose"]["ties"] == 5 for pair in result["pairwise"]))

    def test_not_applicable_is_distinct_from_missing(self):
        _, b, k = study()
        form = balanced_form(b)
        for row in form["raters"][1]["ratings"]:
            row["scores"]["citation_fidelity"] = "na"
        report = benchmark.score(b, k, form)
        self.assertTrue(report["coverage"]["complete"])
        self.assertEqual(report["coverage"]["not_applicable"], 9)
        self.assertEqual(report["coverage"]["missing_cells"], 0)
        self.assertEqual(report["methods"]["v3"]["dimensions"]["citation_fidelity"]["n"], 3)
        form["raters"][1]["ratings"][0]["scores"]["citation_fidelity"] = 5
        with self.assertRaises(ValueError):
            benchmark.score(b, k, form)

    def test_unassessed_science_cannot_pass_as_complete_or_error_free(self):
        _, b, k = study()
        form = balanced_form(b)
        for rater in form["raters"]:
            for row in rater["ratings"]:
                for d in b["critical_dimensions"]:
                    row["scores"][d] = "na"
        report = benchmark.score(b, k, form)
        self.assertFalse(report["coverage"]["complete"])
        self.assertEqual(report["coverage"]["critical_unassessed"], 18)
        self.assertEqual(report["pairwise"][0]["critical"]["ties"], 0)

    def test_synthetic_source_cannot_be_relabelled_by_ratings(self):
        spec, b, k = study()
        form = balanced_form(b)
        form["synthetic"] = False
        self.assertTrue(benchmark.score(b, k, form)["synthetic"])
        packet = benchmark.prepare({**spec, "synthetic": False, "minimum_raters": 3})
        report = benchmark.score(**packet, ratings=balanced_form(packet["blind"]))
        self.assertFalse(report["coverage"]["complete"])
        self.assertEqual(report["coverage"]["expected"], 27)

    def test_invalid_ratings_fail_closed(self):
        _, b, k = study()
        for bad in (
            "duplicate rater",
            "duplicate candidate",
            "unknown candidate",
            "critical",
            "extra dimension",
            "noninteger",
            "zero",
            "boolean",
            "invalid synthetic",
        ):
            form = balanced_form(b)
            rater = form["raters"][0]
            row = rater["ratings"][0]
            if bad == "duplicate rater":
                form["raters"].append(rater)
            elif bad == "duplicate candidate":
                rater["ratings"].append(row)
            elif bad == "unknown candidate":
                row["candidate"] = "not in blind packet"
            elif bad == "critical":
                row["critical_errors"] = ["readability"]
            elif bad == "extra dimension":
                row["scores"]["overall"] = 5
            elif bad == "invalid synthetic":
                form["synthetic"] = 1
            else:
                row["scores"]["readability"] = {"noninteger": 3.5, "zero": 0, "boolean": True}[bad]
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                benchmark.score(b, k, form)


if __name__ == "__main__":
    unittest.main()
