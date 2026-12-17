"""Synthetic paragraph transitions, promise tracking and field glossary cases."""

from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rh3 import story
from rh3.documents import Document, read_documents

ROOT = Path(__file__).resolve().parents[1]


def document(text, before=None, key="d", path="sample.md"):
    return Document(
        key, "manuscript", path, text, [f"line {i + 1}" for i in range(len(text.splitlines()))], before
    )


def run(text, before=None, **cfg):
    report = story.audit(cfg, {"d": document(text, before)})
    json.dumps(report, allow_nan=False, ensure_ascii=False)
    return report


def codes(result):
    return {x["code"] for x in result["findings"]}


PROMISE = {
    "id": "delay",
    "question": ["how long", "duration"],
    "method": ["timestamp"],
    "support": ["average delay"],
    "answer": ["latency", "delay was not measured"],
}

PAPER = """## Introduction
We ask how long a package waits.

## Methods
We record the arrival timestamp.

## Results
The average delay was 5 s.

## Conclusion
Latency depends on the arrival rate.
"""


class OutlineTests(unittest.TestCase):
    def test_combined_synthetic_project_reports_known_unresolved_tasks(self):
        folder = ROOT / "examples/v3"

        def read(name):
            return (folder / name).read_bytes()

        docs = read_documents([dict(id="paper", role="paper", path="paper.md", before="before.md")], read)
        cfg = json.loads(read("story.json"))
        report = story.audit(cfg, docs)
        self.assertTrue({"STORY_ANSWER_MISSING", "STORY_REPEAT", "TERM_ACRONYM_UNUSED"} <= codes(report))
        self.assertTrue(any(row["role"] == "caption" for row in report["outline"]))
        self.assertEqual([p["id"] for p in report["promises"] if not p["answer"]], ["time"])

    def test_reverse_outline_tracks_paragraph_roles_topic_and_locators_without_raw_body(self):
        report = run(PAPER)
        outline = report["outline"]
        self.assertEqual([p["role"] for p in outline], ["question", "method", "finding", "answer"])
        self.assertEqual([p["location"] for p in outline], ["d:line 2", "d:line 5", "d:line 8", "d:line 11"])
        self.assertIn("arrival", outline[1]["topics"])
        self.assertNotIn("The average delay was", json.dumps(report))
        self.assertNotIn("We record the", json.dumps(report))

    def test_preserve_wrapped_paragraph_and_map_acronym_to_actual_line(self):
        text = "## Introduction\nThe sensor uses an\nRC module.\n\n## Methods\nWe use a routing check (RC)."
        result = run(text)
        self.assertEqual(len(result["outline"]), 2)
        item = next(r for r in result["findings"] if r["code"] == "TERM_ACRONYM_LATE")
        self.assertEqual(item["location"], "d:line 3")

    def test_declared_promises_use_named_sections_and_literal_aliases_not_substrings(self):
        r = run(PAPER, promises=[PROMISE])
        self.assertEqual(r["promises"][0]["answer"], ["d:line 11"])
        self.assertFalse(any(c.endswith("_MISSING") for c in codes(r)))
        r = run(
            PAPER.replace("timestamp", "timestamped").replace("Latency depends", "Weight depends"),
            promises=[PROMISE],
        )
        self.assertTrue({"STORY_METHOD_MISSING", "STORY_ANSWER_MISSING"} <= codes(r))
        self.assertNotIn("STORY_SUPPORT_MISSING", codes(r))

    def test_a_bounded_non_answer_can_be_an_explicit_answer_not_an_omission(self):
        r = run(
            PAPER.replace("Latency depends on the arrival rate.", "Delay was not measured."),
            promises=[PROMISE],
        )
        self.assertNotIn("STORY_ANSWER_MISSING", codes(r))
        r = run(
            PAPER.replace("Latency depends on the arrival rate.", "Does latency depend on arrivals?"),
            promises=[PROMISE],
        )
        self.assertIn("STORY_ANSWER_MISSING", codes(r))
        r = run(
            PAPER.replace(
                "Latency depends on the arrival rate.", "Does latency matter? We need further research."
            ),
            promises=[PROMISE],
        )
        self.assertIn("STORY_ANSWER_MISSING", codes(r))

    def test_evidence_in_a_method_alone_is_not_a_reported_result(self):
        r = run(PAPER.replace("## Results", ""), promises=[PROMISE])
        self.assertIn("STORY_SUPPORT_MISSING", codes(r))

    def test_explicit_promises_explain_bridges_between_different_terms(self):
        text = PAPER.replace(
            "We record the arrival timestamp.", "The sensor stores each timestamp automatically."
        )
        r = run(text, promises=[PROMISE])
        self.assertIn("promise:delay", r["outline"][2]["bridge"]["shared"])
        self.assertIn("quantity", r["outline"][2]["evidence_signals"])

    def test_intro_excerpt_is_not_a_failed_complete_paper(self):
        r = run("## Introduction\nWe ask whether rainfall predicts flooding.")
        self.assertNotIn("STORY_PROMISE_REVIEW", codes(r))
        self.assertEqual(r["promises"][0]["status"], "not_checked")

    def test_inferred_promises_only_review_when_there_is_an_opening_question(self):
        intro = "## Introduction\nWe ask whether rainfall predicts flooding.\n\n## Conclusion\n"
        self.assertIn("STORY_PROMISE_REVIEW", codes(run(intro + "The samples were free of sediment.")))
        self.assertNotIn("STORY_PROMISE_REVIEW", codes(run(intro + "Rainfall showed no association.")))
        self.assertNotIn("STORY_PROMISE_REVIEW", codes(run("A local edit without a research question.")))

    def test_count_direction_in_both_languages(self):
        for left in range(5):
            for right in range(5):
                for direction, en, th in (
                    (-1, "Fewer", "น้อยกว่า"),
                    (0, "The same number of", "เท่ากับ"),
                    (1, "More", "มากกว่า"),
                ):
                    tail = "after training than after rest" if direction else "after either outcome"
                    for text in (
                        f"# Results\nAfter training, {left} of 4 users completed the task. "
                        f"After rest, {right} of 4 users completed the task.\n# Conclusion\n"
                        f"{en} users completed the task {tail}.",
                        f"# ผลการวิจัย\nหลังฝึก ผู้เข้าร่วมทำงานเสร็จ {left} จาก 4 คน "
                        f"หลังพัก ผู้เข้าร่วมทำงานเสร็จ {right} จาก 4 คน\n# บทสรุป\n"
                        f"จำนวนผู้ทำงานเสร็จหลังฝึก{th}จำนวนผู้ทำงานเสร็จหลังพัก",
                    ):
                        expected = direction != (left > right) - (left < right)
                        self.assertEqual("STORY_COUNT_CONFLICT" in codes(run(text)), expected, text)

    def test_counts_and_shares_can_point_in_opposite_directions(self):
        data = "# Results\nIn A, 3 of 10 samples passed. In B, 2 of 4 samples passed.\n# Conclusion\n"
        for claim, basis, conflict in (
            ("More samples passed in A than in B.", "count", False),
            ("Fewer samples passed in A than in B.", "count", True),
            ("The same number of samples passed in A and in B.", "count", True),
            ("A higher percentage of samples passed in A than in B.", "proportion", True),
            ("A lower share of samples passed in A than in B.", "proportion", False),
            ("The same proportion of samples passed in A and B.", "proportion", True),
        ):
            with self.subTest(claim=claim):
                report = run(data + claim)
                (check,) = report["count_comparisons"]
                self.assertEqual(check["basis"], basis)
                self.assertEqual(check["denominators"], [10, 4])
                self.assertIsNone(check["denominator"])
                self.assertEqual(check["status"], "conflict" if conflict else "consistent")
                self.assertEqual(f"STORY_{basis.upper()}_CONFLICT" in codes(report), conflict)

    def test_share_ties_and_near_ties_do_not_use_rounded_rates(self):
        claim = "# Conclusion\nThe same proportion of devices failed in A and in B."
        for x, n, y, d, conflict in (
            (3, 9, 1, 3, False),
            (999999999998, 999999999999, 999999999997, 999999999998, True),
        ):
            report = run(
                f"# Results\nIn A, {x} of {n} devices failed. In B, {y} of {d} devices failed.\n" + claim
            )
            (check,) = report["count_comparisons"]
            self.assertEqual(check["status"], "conflict" if conflict else "consistent")

    def test_thai_count_vs_share_and_unsupported_readings(self):
        data = "# ผลการวิจัย\nหลังฝึก ผู้เข้าร่วมทำงานเสร็จ 3 จาก 10 คน หลังพัก ผู้เข้าร่วมทำงานเสร็จ 2 จาก 4 คน\n# บทสรุป\n"
        for prefix, word, conflict in (
            ("จำนวน", "มากกว่า", False),
            ("สัดส่วน", "สูงกว่า", True),
            ("ร้อยละ", "ต่ำกว่า", False),
            ("เปอร์เซ็นต์", "เท่ากับ", True),
        ):
            report = run(data + f"{prefix}ผู้ทำงานเสร็จหลังฝึก{word}{prefix}ผู้ทำงานเสร็จหลังพัก")
            (check,) = report["count_comparisons"]
            self.assertEqual(check["status"], "conflict" if conflict else "consistent")
        samples = "# ผลการวิจัย\nในกลุ่มก ตัวอย่างผ่าน 3 จาก 10 ชิ้น ในกลุ่มข ตัวอย่างผ่าน 2 จาก 4 ชิ้น\n# บทสรุป\n"
        claim = "สัดส่วนตัวอย่างผ่านในกลุ่มกสูงกว่าสัดส่วนตัวอย่างผ่านในกลุ่มข"
        self.assertIn("STORY_PROPORTION_CONFLICT", codes(run(samples + claim)))
        full = "สัดส่วนผู้เข้าร่วมทำงานเสร็จหลังฝึกสูงกว่าสัดส่วนผู้เข้าร่วมทำงานเสร็จหลังพัก"
        self.assertIn("STORY_PROPORTION_CONFLICT", codes(run(data + full)))
        self.assertFalse(run(samples.replace("4 ชิ้น", "4 ชิ้น ไม่ใช่ผลจริง") + claim)["count_comparisons"])
        self.assertFalse(run(samples.replace("4 ชิ้น", "4 ชุด") + claim)["count_comparisons"])
        self.assertFalse(run(samples + claim + "อย่างมีนัยสำคัญ")["count_comparisons"])
        self.assertFalse(run(samples.replace("2 จาก 4", "0 จาก 0") + claim)["count_comparisons"])

    def test_count_direction_requires_unambiguous_matching_conditions(self):
        result = "# Results\nIn A, 2 of 5 people returned.\nIn B, 4 of 5 people returned."
        answer = "Fewer people returned in B than in A."

        def conflict(body, claim):
            return "STORY_COUNT_CONFLICT" in codes(run(body + "\n# Conclusion\n" + claim))

        self.assertTrue(conflict(result, answer))
        self.assertTrue(conflict(result, answer.replace(" in B", "\nin B")))
        self.assertFalse(conflict(result, "It was not the case that\n" + answer))
        self.assertFalse(conflict(result, "More people returned in A\nthan in C."))
        self.assertFalse(
            conflict(
                "# ผลการวิจัย\nหลังฝึก ผู้ป่วยทำงานเสร็จ 2 จาก 4 คน หลังพัก ผู้ใช้ทำงานเสร็จ 3 จาก 4 คน",
                "จำนวนผู้ทำงานเสร็จหลังฝึกมากกว่าจำนวนผู้ทำงานเสร็จหลังพัก",
            )
        )
        self.assertFalse(conflict(result, answer.replace("Fewer", "More")))
        for claim in (
            "Fewer people returned in B than in C.",
            "Fewer people left in B than in A.",
            "Fewer people returned in B than in A?",
            "It is unclear whether fewer people returned in B.",
        ):
            self.assertFalse(conflict(result, claim))
        self.assertTrue(conflict(result.replace("4 of 5", "4 of 6"), answer))
        for body in (
            result.replace("4 of 5", "0 of 0"),
            result.replace("4 of 5", "7 of 5"),
            result + "\nIn A, 5 of 5 people returned.",
            result.replace("In A", "In B"),
        ):
            self.assertFalse(conflict(body, answer))

    def test_abrupt_jump_and_loss_of_intermediate_bridge_are_different_findings(self):
        first = "Frost permanently damages orchard trees."
        bridge = "Orchard trees need sensors that measure soil moisture."
        last = "Sensors transmit moisture readings by radio."
        text = first + "\n\n" + last
        previous = first + "\n\n" + bridge + "\n\n" + last
        self.assertIn("STORY_BRIDGE_REVIEW", codes(run(text)))
        self.assertIn("STORY_BRIDGE_LOST", codes(run(text, previous)))
        self.assertNotIn("STORY_BRIDGE_LOST", codes(run(previous, previous)))
        self.assertNotIn("STORY_BRIDGE_LOST", codes(run(text, previous.replace(bridge, "Different topic."))))

    def test_loss_of_a_linking_sentence_within_a_trimmed_paragraph(self):
        start = "Farmers monitor orchard trees."
        end = "Sensors transmit moisture readings by radio."
        for split in (" ", "\n\n"):
            before = start + " Orchard trees require sensors." + split + end
            after = start + split + end
            with self.subTest(split=split):
                self.assertIn("STORY_BRIDGE_LOST", codes(run(after, before)))
                self.assertNotIn("STORY_BRIDGE_LOST", codes(run(after, after)))

    def test_shared_concept_explains_a_transition_and_thai_continuity(self):
        text = "Rainfall increased response latency.\n\nProcessing delay affected packet loss."
        r = run(text, glossary=[dict(term="latency", kind="standard", aliases=["processing delay"])])
        self.assertNotIn("STORY_BRIDGE_REVIEW", codes(r))
        self.assertIn("latency", r["outline"][1]["bridge"]["shared"])
        text = "## บทนำ\nงานนี้ศึกษาว่าความชื้นส่งผลอย่างไร\n\n## บทสรุป\nไม่พบความสัมพันธ์กับความชื้น"
        self.assertNotIn("STORY_PROMISE_REVIEW", codes(run(text)))

    def test_supports_thai_headings_and_exact_anchors(self):
        text = "บทนำ\nเราต้องการทราบว่าเกิดการรอนานแค่ไหน\n\nผลการทดลอง\nเวลารอ 5 นาที\n\nสรุปผล\nยังไม่พบข้อสรุป"
        r = run(
            text, promises=[dict(id="waiting", question=["นานแค่ไหน"], support=["เวลารอ"], answer=["เวลารอ"])]
        )
        self.assertEqual(r["promises"][0]["support"], ["d:line 5"])
        self.assertIn("STORY_ANSWER_MISSING", codes(r))

    def test_ignore_code_math_references_and_do_not_punish_a_summary_reprise(self):
        claim = "The average delay was five seconds."
        text = (
            f"# Abstract\n{claim}\n\n# Results\n{claim}\n\n```\nXXX\n```\n\n$XYZ$\n\n# References\nAAA 2020"
        )
        r = run(text)
        self.assertNotIn("STORY_REPEAT", codes(r))
        self.assertEqual(r["terms"], [])

    def test_select_a_single_document_keep_office_paragraph_locators(self):
        doc = document(
            "Methods\nWe calibrated sensors.\nSensors recorded readings.", key="x", path="sample.docx"
        )
        doc.locators = ["p2", "p5", "p8"]
        r = story.audit({"document": "x"}, {"first": document("ABC"), "x": doc})
        self.assertEqual([p["location"] for p in r["outline"]], ["x:p5", "x:p8"])
        self.assertNotIn("TERM_ACRONYM_UNDEFINED", codes(r))

    def test_non_prose_export_is_not_treated_as_a_long_prose_paragraph(self):
        doc = document("ID,TIME\n" + "CODE,123\n" * 5000, path="records.csv")
        r = story.audit({}, {"d": doc})
        self.assertEqual(codes(r), {"STORY_NO_PROSE"})
        self.assertFalse(r["outline"])

    def test_plain_text_without_blank_lines_uses_line_boundaries(self):
        doc = document("Introduction\nA question.\nA premise.\nMethods\nAnother premise.", path="a.txt")
        r = story.audit({}, {"d": doc})
        self.assertEqual([o["location"] for o in r["outline"]], ["d:line 2", "d:line 3", "d:line 5"])


class TermTests(unittest.TestCase):
    def test_auto_dictionary_proposes_explicit_definitions_without_asserting_novelty(self):
        text = "We define a silent interval as a block without samples. Each silent interval is counted."
        r = run(text)
        self.assertEqual(r["terms"][0]["term"], "silent interval")
        self.assertEqual(r["terms"][0]["kind"], "candidate")
        self.assertEqual(r["terms"][0]["definition_at"], "d:line 1")
        r = run("เราเรียกว่า “ช่วงเงียบ” หมายถึงช่วงที่ไม่มีข้อมูล เรานับทุกช่วงเงียบ")
        self.assertEqual(r["terms"][0]["term"], "ช่วงเงียบ")

    def test_declared_standard_acronym_not_flagged_twice_or_forced_to_expand(self):
        r = run("Users accessed the API.", glossary=[dict(term="API", kind="standard")])
        self.assertNotIn("TERM_ACRONYM_UNDEFINED", codes(r))
        self.assertEqual(len(r["terms"]), 1)
        self.assertEqual(run("We used P1 as a label for session S2.")["terms"], [])

    def test_automatic_dictionary_accepts_both_expansion_orders_and_reports_conflicts(self):
        for text in [
            "Mean absolute error (MAE) was measured. MAE averaged 3.",
            "MAE (mean absolute error) was measured. MAE averaged 3.",
        ]:
            with self.subTest(text=text):
                result = run(text)
                self.assertEqual(result["terms"][0]["acronym"], "MAE")
                self.assertEqual(result["terms"][0]["term"].lower(), "mean absolute error")
                self.assertFalse(codes(result))
        text = "A routing check (RC) was repeated.\n\nFig. 1. Route count (RC) by batch."
        self.assertIn("TERM_ACRONYM_CONFLICT", codes(run(text)))
        self.assertIn("TERM_CAPTION_CONFLICT", codes(run(text)))
        first_caption = "Fig. 1. Route count (RC) by batch.\n\nA routing check (RC) was repeated."
        item = next(f for f in run(first_caption)["findings"] if f["code"] == "TERM_CAPTION_CONFLICT")
        self.assertEqual(item["location"], "d:line 1")

    def test_explicit_glossary_and_auto_expansion_share_one_term(self):
        text = "Mean absolute error (MAE) was measured. MAE averaged 3."
        r = run(text, glossary=[dict(term="mean absolute error", kind="standard")])
        self.assertEqual(len(r["terms"]), 1)
        self.assertEqual(r["terms"][0]["acronym"], "MAE")
        self.assertEqual(r["terms"][0]["kind"], "standard")

    def test_acronym_candidates_respect_first_use_exceptions_and_false_substrings(self):
        text = "The API returned JSON through https://example.invalid/XYZ. The API met the limit."
        self.assertIn("TERM_ACRONYM_UNDEFINED", codes(run(text)))
        result = run(text, known_acronyms=["API", "JSON"])
        self.assertNotIn("TERM_ACRONYM_UNDEFINED", codes(result))
        self.assertNotIn("XYZ", [r["acronym"] for r in result["terms"]])
        self.assertNotIn("TERM_ACRONYM_LATE", codes(run("The RCT applied a routing check (RC). RC was low.")))

    def test_coined_term_needs_operational_definition_not_just_a_name_or_expansion(self):
        term = dict(term="silent interval", kind="coined")
        late = "Each silent interval was counted.\n\nA silent interval means an interval with no samples."
        self.assertIn("TERM_DEFINITION_LATE", codes(run(late, glossary=[term])))
        self.assertIn(
            "TERM_DEFINITION_MISSING", codes(run("A silent interval was counted.", glossary=[term]))
        )
        ok = "A silent interval means an interval with no samples. Each silent interval was counted."
        self.assertFalse(codes(run(ok, glossary=[term])))
        self.assertIn("TERM_DEFINITION_LATE", codes(run(late.replace("\n\n", " "), glossary=[term])))

    def test_first_definition_can_be_on_time_but_too_far_into_the_body(self):
        text = "The study sampled blocks.\n\nA silent interval means a block without readings. We counted each silent interval."
        cfg = dict(term="silent interval", kind="coined", definition="block without readings")
        r = run(text, glossary=[cfg], early_paragraphs=1)
        self.assertIn("TERM_EARLY_REVIEW", codes(r))
        self.assertNotIn("TERM_DEFINITION_LATE", codes(r))

    def test_adapted_definition_requires_recorded_source_and_change_in_context(self):
        term = dict(
            term="response gap",
            kind="adapted",
            definition="time until a reply",
            source="[7]",
            change="exclude weekends",
        )
        text = (
            "A response gap is the time until a reply [7]. We exclude weekends. We report each response gap."
        )
        self.assertFalse(codes(run(text, glossary=[term])))
        self.assertFalse(codes(run(text.replace(" [7]", "[7]"), glossary=[term])))
        text = text.replace(" [7]", "").replace("exclude weekends", "record weekday")
        self.assertIn("TERM_ADAPTATION_MISSING", codes(run(text, glossary=[term])))

    def test_unused_terms_variants_and_caption_drift_are_explicit_not_guessed(self):
        cfg = [
            dict(term="queue length", kind="standard", avoid=["queue size"]),
            dict(term="waiting time", kind="standard"),
        ]
        text = "We report queue length.\n\nFigure 2. Queue size by arm."
        self.assertTrue({"TERM_CAPTION_CONFLICT", "TERM_UNUSED"} <= codes(run(text, glossary=cfg)))
        self.assertIn("TERM_VARIANT", codes(run("Queue size was recorded.", glossary=cfg)))
        self.assertNotIn("TERM_VARIANT", codes(run("Queue size was recorded.")))

    def test_thai_coined_definition_and_acronym_in_local_language(self):
        cfg = [dict(term="ช่วงเงียบ", kind="coined", acronym="SI")]
        text = "ช่วงเงียบ (SI) หมายถึงช่วงที่ไม่มีข้อมูล เรานับทุกช่วงเงียบด้วย SI"
        self.assertFalse(codes(run(text, glossary=cfg)))

    def test_invalid_routes_and_ambiguous_glossary_rejected(self):
        term = dict(term="check", kind="coined")
        for spec in [
            dict(document="missing"),
            dict(glossary=[{}]),
            dict(glossary=[term, term]),
            dict(glossary=[dict(term="a", kind=[])]),
            dict(known_acronyms=["all"]),
            dict(early_paragraphs=True),
            dict(promises=[dict(id="x", question=[], answer=["a"])]),
            dict(promises=[PROMISE, PROMISE]),
            dict(unknown="bad"),
        ]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                run("Text.", **spec)
