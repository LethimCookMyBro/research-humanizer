"""Regression pairs are public and synthetic; no language model is scored."""

import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.semantics import compare, signature

ROOT = Path(__file__).resolve().parents[1]


class MeaningTests(unittest.TestCase):
    def test_only_whole_group_observations_can_move_together(self):
        for left, join, right in (
            ('Group A had 10 events', ' and ', 'group B had 20 events'),
            ('Site North recorded 10 visits', ' and ', 'site South recorded 20 visits'),
            ('ทีมฟ้ารายงาน 10 เหตุการณ์', ' ส่วน', 'ทีมทองรายงาน 20 เหตุการณ์'),
        ):
            original, reverse = left + join + right, right + join + left
            self.assertFalse(self.codes(original, reverse))
            self.assertIn('SEMANTIC_ATTACHMENT', self.codes(original, reverse.replace('20', '30')))
            self.assertIn('SEMANTIC_ATTACHMENT', self.codes(original, reverse + ' later'))

    def test_unsourced_design_upgrade(self):
        self.assertIn(
            'DESIGN_CHANGED', self.codes('We measured latency.', 'We measured latency in a controlled study.')
        )
        self.assertFalse(self.codes('We controlled for age.', 'Age was controlled for.'))

    def test_leading_thai_percent_and_group_labels(self):
        self.assertIn('MEASUREMENT_CHANGED', self.codes('เพิ่มขึ้นร้อยละ 20', 'เพิ่มขึ้น 20 คะแนน'))
        self.assertNotIn('MEASUREMENT_CHANGED', self.codes('เพิ่มขึ้นร้อยละ 20', 'เพิ่มขึ้น 20 เปอร์เซ็นต์'))
        self.assertEqual(signature('20 จุดร้อยละ')['MEASUREMENT'], ['pp'])
        for source, candidate in (
            (
                'Group A had 10 events and group B had 20 events.',
                'Group B had 10 events and group A had 20 events.',
            ),
            ('กลุ่ม ก พบ 10 ครั้ง ส่วนกลุ่ม ข พบ 20 ครั้ง', 'กลุ่ม ข พบ 10 ครั้ง ส่วนกลุ่ม ก พบ 20 ครั้ง'),
        ):
            self.assertIn('SEMANTIC_ATTACHMENT', self.codes(source, candidate))
            self.assertFalse(self.codes(source.replace('20', '10'), candidate.replace('20', '10')))

    def test_thai_points_and_legacy_locations(self):
        self.assertIn('MEASUREMENT_CHANGED', self.codes('เพิ่มขึ้น 20 จุดร้อยละ', 'เพิ่มขึ้น 20 ร้อยละ'))
        change = compare('Header\nThe time was 12 s.', 'Header\nThe time was 21 s.')
        self.assertTrue(all('line 2' in item['location'] for item in change['findings']))

    def test_period_and_claim_local_qualifiers(self):
        for old, new in (
            ('Rates were collected daily.', 'Rates were collected weekly.'),
            ('เก็บข้อมูลรายเดือน', 'เก็บข้อมูลรายปี'),
            ('A failed. B did not respond.', 'A did not fail. B responded.'),
            ('System A might stop. System B runs.', 'System A stops. System B might run.'),
            ('A increased. B decreased.', 'A decreased. B increased.'),
            ('This trial used Sorter v1.4.', 'This trial used Sorter v1.5.'),
        ):
            with self.subTest(old=old):
                self.assertTrue(self.codes(old, new))

    def codes(self, before, after, **options):
        return {row['code'] for row in compare(before, after, **options)['findings']}

    def test_counterexamples_and_controls(self):
        for pair in json.loads((ROOT / 'examples/v3/pairs.json').read_text(encoding='utf-8')):
            with self.subTest(pair=pair['id']):
                codes = self.codes(pair['before'], pair['after'])
                if pair['expected']:
                    self.assertTrue(any(pair['expected'] in code for code in codes), codes)
                else:
                    self.assertEqual(codes, set())

    def test_numerical_and_citation_reassignment_after_movement(self):
        before = 'A cost 15 kg [1]. B cost 6 kg [2]. C cost 1 kg [3].'
        after = 'C cost 1 kg [3]. A needed 6 kg [2]. B needed 15 kg [1].'
        finding = next(row for row in compare(before, after)['findings'] if 'ATTACHMENT' in row['code'])
        self.assertIn('clause', finding['location'])
        self.assertIn('action', finding)

    def test_changed_direction_with_stable_global_counts(self):
        changes = self.codes(
            'Speed rose and stayed high. Noise fell.', 'Speed fell and stayed high. Noise rose.'
        )
        self.assertIn('SEMANTIC_ATTACHMENT', changes)

    def test_protect_negatives_and_exact_quotes(self):
        self.assertIn('QUOTE_CHANGED', self.codes('He said “up”.', 'He said “down”.'))
        self.assertTrue(self.codes('ไม่พบความแตกต่าง', 'พบความแตกต่าง'))
        self.assertTrue(self.codes('Observations were excluded.', 'Observations were included.'))

    def test_locked_terms_drop(self):
        self.assertIn('LOCKED_TERM_CHANGED', self.codes('baseline', 'start', locked_terms=['baseline']))

    def test_equivalence_never_certified(self):
        report = compare('A', 'A')
        self.assertEqual(report['semantic_equivalence'], 'not_established')
        self.assertFalse(report['findings'])

    def test_language_pairs_share_direction_and_measurement(self):
        for key in ('DIRECTION', 'MEASUREMENT'):
            self.assertEqual(
                signature('Demand fell by 12%.')[key], signature('ความต้องการลดลง 12 เปอร์เซ็นต์')[key]
            )

    def test_context_ambiguity_kept_for_review(self):
        result = compare('X rose by 2% and Y fell by 5%.', 'X rose by 5% and Y fell by 2%.')
        self.assertTrue(result['findings'])

    def test_no_silent_skip_for_unbounded_clause(self):
        with self.assertRaises(ValueError):
            compare('x' * 100_000, 'y')
