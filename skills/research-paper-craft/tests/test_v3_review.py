import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.review import assess, summarize
from rh3.documents import read_documents


class ReviewerTests(unittest.TestCase):
    def test_legacy_figure_word_and_prose_modules_reach_the_right_lens(self):
        routes = {'figures': 'visuals', 'prose_numbers': 'statistics', 'docx': 'editor'}
        report = summarize(
            [dict(code='CHECK', module=module, severity='review') for module in routes], routes
        )
        self.assertEqual({f['module']: f['lens'] for f in report['findings']}, routes)
        for reviewer in report['reviewers']:
            for module, expected in routes.items():
                if reviewer['lens'] == expected:
                    self.assertIn(module, reviewer['evidence_modules'])

    def assess(self, text, **options):
        docs = read_documents([dict(id='study', role='paper', path='a.md')], lambda _: text.encode())
        return assess(options, docs)

    def test_ten_lenses_have_executable_checks_locations_and_actions(self):
        text = """The intervention caused improvement.
We randomized assignment.
There was no effect (p = 0.63).
The number of samples was 20.
Experts say the method is best.
Data are available on request.
Fig. 2. Error rates.
This groundbreaking study is unique.
Contact research@example.org.
[TBD]"""
        result = self.assess(text, design='observational', anonymous=True, terms_to_check=['samples'])
        self.assertEqual(len({r['lens'] for r in result['findings']}), 10)
        for row in result['findings']:
            self.assertIn('study:line ', row['location'])
            self.assertTrue(row['action'])
        report = summarize(result['findings'], ['review'])
        self.assertEqual(len(report['reviewers']), 10)
        self.assertTrue(all(lens['finding_ids'] for lens in report['reviewers']))
        self.assertNotIn('probability', report['risk'])
        self.assertEqual(report['status'], 'blocked')

    def test_local_negation_first_and_second_sentence(self):
        for gap in (' ', '\n'):
            report = self.assess(
                'No data were missing.' + gap + 'Noise caused errors.', design='observational'
            )
            self.assertIn('REVIEW_CAUSAL', {r['code'] for r in report['findings']})
        for sample in ('We did not conduct a randomized trial.', 'เราไม่ได้สุ่มจัดกลุ่ม'):
            self.assertFalse(self.assess(sample, design='observational')['findings'])
        result = self.assess('No participants withdrew after randomized assignment.', design='observational')
        self.assertIn('REVIEW_DESIGN', {r['code'] for r in result['findings']})

    def test_scientific_probability_notation(self):
        self.assertFalse(self.assess('p < 0.5 x 10^{-3}')['findings'])
        for example, invalid in (
            ('3 x 10^{2}', True),
            ('2 × 10⁻⁴', False),
            ('2 × 10^-4', False),
            ('2e-4', False),
            ('−0.1', True),
            ('1.1 × 10²', True),
            ('2 × 10⁻¹', False),
        ):
            with self.subTest(example=example):
                rows = self.assess('p = ' + example + '.')['findings']
                self.assertEqual('REVIEW_P_RANGE' in {r['code'] for r in rows}, invalid)

    def test_significance_direction_and_declared_threshold(self):
        for text in (
            'Statistically significant (p = .08, α = .05).',
            'Not significant at alpha = .1 (p <= .05).',
            'No statistically significant difference (p < 2 × 10⁻², alpha = .02).',
            'แตกต่างอย่างมีนัยสำคัญทางสถิติ (p >= .08, α = .01)',
            'ไม่พบความแตกต่างอย่างมีนัยสำคัญทางสถิติ (p ≤ .001, α = .05)',
            'ไม่มีนัยสำคัญทางสถิติ (p = 3e-3, α = .01)',
        ):
            with self.subTest(text=text):
                rows = self.assess(text)['findings']
                self.assertEqual(
                    [(r['code'], r['severity']) for r in rows], [('REVIEW_P_SIGNIFICANCE', 'major')]
                )

    def test_threshold_probes_are_not_test_results(self):
        for text in (
            'The result was statistically significant (p > .05).',
            'The result was non-significant (p < .05).',
            'ผลไม่แตกต่างกันอย่างมีนัยสำคัญทางสถิติ (p = .003)',
        ):
            with self.subTest(text=text):
                (row,) = self.assess(text)['findings']
                self.assertEqual((row['code'], row['severity']), ('REVIEW_P_SIGNIFICANCE', 'review'))
                self.assertIn('0.05', row['message'])

    def test_no_cross_endpoint_inference_or_ambiguous_bounds(self):
        for text in (
            'The difference was significant (p = .08, alpha = .10).',
            'We chose alpha = .01.\nThe difference was not significant (p = .02).',
            'No outliers were removed, and results were statistically significant (p = .03).',
            'We did not infer equivalence (p = .7).',
            'ไม่พบผลอย่างมีนัยสำคัญทางสถิติ (p > .05)',
            'No significant difference (p = .03, α = .01).',
            'Significant (p = .05).',
            'Not significant (p ≤ .05).',
            'Significant (p ≥ .05).',
            'No significant effect (p < .20).',
            'Significant (p > .01).',
            'A was significant (p < .01); B was not significant (p = .3).',
            'No effect on A. For B, p = .31.',
            'No difference was detected (p = .26).',
            'The effects cannot be treated as equivalent (p = .32).',
            'There was no statistically significant difference (p = .11).',
            'It is unclear whether the effect is significant (p = .25).',
            'The effect was clinically significant (p = .19).',
            'The two groups were not equivalent (p = .25).',
            'ไม่แตกต่างอย่างมีนัยสำคัญทางสถิติ (p ≥ .07)',
            'ผลมีนัยสำคัญทางคลินิก (p = .24)',
        ):
            with self.subTest(text=text):
                self.assertFalse(self.assess(text)['findings'])

    def test_range_checks_still_run_for_multiple_results(self):
        for op, bad in (('<=', '−.2'), ('>=', '1.2')):
            rows = self.assess(f'p = .3 and p {op} {bad}.')['findings']
            self.assertEqual([r['code'] for r in rows], ['REVIEW_P_RANGE'])

    def test_adequate_context_and_negative_causal_language(self):
        self.assertFalse(
            self.assess(
                'We cannot infer that noise caused the change.\n'
                'As shown in Fig. 1, the delays varied.\nFig. 1. Delays.\n'
                'There was no evidence of an effect (p = 0.3).',
                design='observational',
            )['findings']
        )

    def test_thai_conclusion_and_numbers(self):
        codes = {
            f['code'] for f in self.assess('การฝึกทำให้คะแนนเพิ่มขึ้น\np = 1.4', design='descriptive')['findings']
        }
        self.assertTrue({'REVIEW_CAUSAL', 'REVIEW_P_RANGE'} <= codes)

    def test_no_actual_safety_or_acceptance_certification(self):
        report = summarize([], ['review'])
        self.assertEqual(report['status'], 'no_flags_in_checked_scope')
        self.assertFalse(report['ready_to_submit'])
        self.assertEqual(report['risk']['counts']['major'], 0)
        self.assertEqual(summarize([], [], incomplete=True)['status'], 'incomplete')

    def test_risk_score_never_dilutes_critical_issue(self):
        results = self.assess('TODO\nContact research@example.org.', anonymous=True)['findings']
        report = summarize(results, ['review'])
        self.assertEqual(report['risk']['highest'], 'critical')
        self.assertEqual(report['findings'][0]['severity'], 'critical')
        self.assertEqual(len({f['id'] for f in report['findings']}), len(results))

    def test_invalid_options(self):
        for invalid in (
            dict(anonymous='true'),
            dict(design='auto'),
            dict(terms_to_check='a'),
            dict(suppress=True),
        ):
            with self.subTest(options=invalid), self.assertRaises(ValueError):
                self.assess('Study', **invalid)
