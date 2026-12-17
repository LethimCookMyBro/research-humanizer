"""Review responses are drafts tied to changed lines, never a completion checkbox."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.documents import read_documents
from rh3.rebuttal import audit


class RebuttalTests(unittest.TestCase):
    def test_reason_cannot_claim_an_unverified_change(self):
        self.decision.update(status='declined', reason='We already added the mean.')
        report = self.audit()
        self.assertIn('REBUTTAL_OVERCLAIM', {r['code'] for r in report['findings']})
        self.assertNotIn('We already added the mean.', report['draft'])
        self.decision['reason'] = 'The added complexity would obscure the result.'
        self.assertIn(self.decision['reason'], self.audit()['draft'])

    def test_excerpt_must_overlap_changed_text(self):
        self.docs['main'].before = 'Overview\nThe mean was 9.\nLimitations apply.'
        self.docs['main'].text = 'Overview\nThe mean was 8.\nLimitations apply.'
        self.decision['contains'] = 'mean'
        self.assertEqual(self.audit()['coverage']['located_changes'], 0)
        self.decision['contains'] = 'mean was 8'
        self.assertEqual(self.audit()['coverage']['located_changes'], 1)

    def setUp(self):
        self.data = {
            'old.md': b'Overview\nThe mean was 1.\nLimitations apply.',
            'new.md': b'Overview\nThe median was 1.\nLimitations apply.',
            'review.txt': b'1. Explain the estimator.\n2. Add the appendix.',
        }
        self.docs = read_documents(
            [dict(id='main', role='paper', path='new.md', before='old.md')], self.data.__getitem__
        )
        self.comments = [
            dict(id='A', path='review.txt'),
            dict(id='B', text='- Explain the estimator.\n- Remove the appendix.'),
        ]
        self.decision = dict(
            id='A.1',
            status='changed',
            document='main',
            lines=[2, 2],
            contains='median',
            reason='The source calculation used the median.',
        )
        self.spec = dict(reviews=self.comments, decisions=[self.decision])

    def audit(self):
        return audit(self.spec, self.data.__getitem__, self.docs)

    def test_split_cluster_conflict_and_coverage(self):
        report = self.audit()
        self.assertEqual(len(report['plan']), 4)
        self.assertEqual(report['coverage']['located_changes'], 1)
        self.assertIn(['A.1', 'B.1'], report['duplicates'])
        self.assertIn('REBUTTAL_CONFLICT', {f['code'] for f in report['findings']})
        self.assertIn('main:line 2', report['draft'])
        self.assertIn('+The median was 1.', report['patch'])
        self.assertNotIn('resolved', report['draft'].lower())

    def test_no_false_done_on_unrelated_edit(self):
        self.decision.update(lines=[1, 1], contains='Overview')
        report = self.audit()
        self.assertEqual(report['coverage']['located_changes'], 0)
        self.assertIn('REBUTTAL_NO_CHANGE', {f['code'] for f in report['findings']})
        self.assertNotIn('source calculation', report['draft'])

    def test_pending_text_cannot_claim_a_change(self):
        self.decision.update(status='planned', response='We have already revised this section.')
        report = self.audit()
        self.assertIn('REBUTTAL_OVERCLAIM', {f['code'] for f in report['findings']})
        self.assertNotIn('already revised', report['draft'])

    def test_missing_evidence_or_decision(self):
        for update in (dict(contains='missing'), dict(lines=[4, 4]), dict(lines=[1, 3], contains='Overview')):
            self.spec['decisions'] = [{**self.decision, **update}]
            self.assertEqual(self.audit()['coverage']['located_changes'], 0)
        self.docs['main'].before = None
        self.assertIn('REBUTTAL_NO_CHANGE', {f['code'] for f in self.audit()['findings']})

    def test_multilingual_and_topic_override(self):
        self.spec = dict(
            reviews=[dict(id='R', text='เพิ่มภาพ; ลบรูปนี้\nอธิบายวิธีวัด')],
            decisions=[
                dict(id='R.1', topic='map', request='add', status='planned'),
                dict(id='R.2', topic='map', request='remove', status='declined', reason='ซ้ำกับตาราง'),
            ],
            language='th',
        )
        report = self.audit()
        self.assertEqual(len(report['plan']), 3)
        self.assertIn('REBUTTAL_CONFLICT', {f['code'] for f in report['findings']})
        self.assertIn('ซ้ำกับตาราง', report['draft'])

    def test_invalid_reference_or_input(self):
        for update in (
            dict(id='UNKNOWN'),
            dict(lines=[2, 1]),
            dict(lines=[True, 2]),
            dict(status='approved'),
        ):
            self.spec['decisions'] = [{**self.decision, **update}]
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.audit()
