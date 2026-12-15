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
