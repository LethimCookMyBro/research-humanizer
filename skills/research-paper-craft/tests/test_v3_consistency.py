import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.consistency import audit
from rh3.documents import read_documents


class ConsistencyTests(unittest.TestCase):
    def test_percentage_points_and_scalar_bounds(self):
        metric = [dict(id='rate', aliases=['ผลต่าง'], unit='pp', expected=20)]
        self.assertFalse(self.codes('ผลต่าง 20 จุดร้อยละ', metrics=metric))
        self.assertIn('FACT_AMBIGUOUS', self.codes('ผลต่าง 20 ร้อยละ', metrics=metric))
        self.assertIn('FACT_AMBIGUOUS', self.codes('ผลต่างมากกว่า 20 จุดร้อยละ', metrics=metric))
        self.assertIn('FACT_AMBIGUOUS', self.codes('ผลต่าง 1,234 จุดร้อยละ', metrics=metric))

    def test_counted_unit_is_not_a_conversion(self):
        spec = [dict(id='events', aliases=['Items'], unit='count', expected=75)]
        self.assertFalse(self.codes('Items: 75 items.', metrics=spec))
        self.assertIn('FACT_AMBIGUOUS', self.codes('Items: 75 seconds.', metrics=spec))

    def test_leading_parenthesized_unit_is_part_of_the_value(self):
        metric = [dict(id='d', aliases=['Latency'], unit='ms')]
        self.assertIn(
            'FACT_VALUE_CONFLICT', self.codes('Latency (ms) was 12.\nLatency (ms) was 26.', metrics=metric)
        )
        self.assertFalse(self.codes('Latency (s) was 1.2.\nLatency was 1200 ms.', metrics=metric))
        self.assertIn('FACT_AMBIGUOUS', self.codes('Latency (s) was 12 ms.', metrics=metric))
        self.assertIn('FACT_AMBIGUOUS', self.codes('Latency was 1e-103 ms.', metrics=metric))

    def run_checks(self, *texts, metrics=None, quant=()):
        data = {f'file{i}.md': t.encode() for i, t in enumerate(texts)}
        docs = read_documents(
            [dict(id=f'f{i}', path=p, role='poster' if i else 'paper') for i, p in enumerate(data)],
            data.__getitem__,
        )
        return audit({'metrics': metrics or []}, docs, quant)

    def codes(self, *texts, **kwargs):
        return {item['code'] for item in self.run_checks(*texts, **kwargs)['findings']}

    def test_auto_matching_across_sections_and_files(self):
        report = self.run_checks(
            '# Abstract\nThe delay was 25 ms.\n# Results\nDelay was 15 ms.', 'Delay: 15 ms.'
        )
        issue = next(item for item in report['findings'] if item['code'] == 'FACT_VALUE_CONFLICT')
        self.assertIn('line 2', issue['location'])
        self.assertIn('line 4', issue['location'])
        self.assertIn('f1', issue['location'])
        self.assertIn('Results', issue['location'])

    def test_cross_language_and_conversion(self):
        metric = dict(id='time', aliases=['Latency', 'เวลา'], unit='s', expected=1.5, tolerance=0.001)
        a = 'Latency was 1500 ms.'
        b = 'เวลาเท่ากับ 1.5 วินาที'
        self.assertFalse(self.codes(a, b, metrics=[metric]))
        self.assertIn('FACT_VALUE_CONFLICT', self.codes(a, b.replace('1.5', '1.6'), metrics=[metric]))

    def test_expected_driven_from_computed_not_reported(self):
        check = dict(id='computed', status='mismatch', rounded=75, reported=80, report_unit='%')
        spec = [dict(id='success', aliases=['success'], unit='%', check='computed')]
        self.assertIn('FACT_SOURCE_CONFLICT', self.codes('Success was 80%.', metrics=spec, quant=[check]))
        self.assertIn('FACT_NO_SOURCE', self.codes('Success was 80%.', metrics=spec))
        self.assertFalse(self.codes('Success was 75%.', metrics=spec, quant=[check]))

    def test_multiple_conditions_are_not_collapsed_when_configured(self):
        spec = [dict(id='temp', aliases=['heat'], where=['batch A'], unit='W', expected=5)]
        self.assertFalse(self.codes('Heat in batch A was 5 W. Heat in batch B was 1 W.', metrics=spec))

    def test_semantic_comparison_without_numbers(self):
        spec = [dict(id='demand', aliases=['demand', 'ความต้องการ'])]
        self.assertIn('FACT_DIRECTION_CONFLICT', self.codes('Demand rose.', 'ความต้องการลดลง', metrics=spec))
        self.assertIn(
            'FACT_INFERENCE_CONFLICT',
            self.codes('Demand was associated with cost.', 'Demand caused cost.', metrics=spec),
        )
        self.assertIn(
            'FACT_SIGNIFICANCE_CONFLICT',
            self.codes('Demand was statistically significant.', 'Demand was not significant.', metrics=spec),
        )

    def test_expected_presence_in_secondary_output(self):
        spec = [dict(id='n', aliases=['Participants'], required_in=['f1'])]
        self.assertIn('FACT_MISSING', self.codes('Participants: 42.', 'Other information.', metrics=spec))

    def test_ambiguous_unsupported_or_missing_units(self):
        spec = [dict(id='delay', aliases=['delay'], unit='ms', expected=25)]
        for line in ('Delay was 1 kg.', 'Delay 30.', 'Delay ranged from 1 to 10 ms.'):
            with self.subTest(line=line):
                self.assertTrue(self.codes(line, metrics=spec))

    def test_fraction_does_not_override_scalar(self):
        spec = [dict(id='rate', aliases=['Rate'], unit='%', expected=75)]
        self.assertFalse(self.codes('Rate: 75% (3 of 4).', metrics=spec))

    def test_false_inputs_do_not_make_a_pass(self):
        for part in (
            dict(aliases=[]),
            dict(tolerance=-1),
            dict(expected=False),
            dict(typo=1),
            dict(check='x', expected=1),
            dict(required_in=['other']),
        ):
            with self.subTest(part=part), self.assertRaises(ValueError):
                self.codes('Rate was 35%.', metrics=[{**dict(id='rate', aliases=['Rate']), **part}])
