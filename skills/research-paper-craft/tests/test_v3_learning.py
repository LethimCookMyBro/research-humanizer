"""Preferences require narrow, affirmative approval and remain project-local."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.learning import audit, manage, propose
from rh3.documents import read_documents


class LearningTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / '.research-humanizer' / 'approved-rules.json'
        self.scope = dict(project='demo', author='author', language='en')
        self.rule = dict(
            id='label',
            kind='prefer',
            term='sample size',
            replacement='cohort size',
            reason='Use the approved study label.',
        )
        self.docs = read_documents(
            [dict(id='main', role='paper', path='x.md', before='y.md')],
            {'x.md': b'Sample size changed.', 'y.md': b'The critical threshold is fixed.'}.__getitem__,
        )

    def manage(self, action, **kw):
        return manage(self.root, self.scope, action, **kw)

    def test_proposal_does_not_persist(self):
        result = propose('name', 'The sample was small.', 'The cohort was small.', 'approved label')
        self.assertEqual(result['term'], 'sample')
        self.assertEqual(result['replacement'], 'cohort')
        self.assertFalse(self.path.exists())

    def test_approval_required_for_all_mutations(self):
        for action in ('add', 'update', 'forget'):
            with self.assertRaises(ValueError):
                self.manage(action, rule=self.rule)
        self.assertFalse(self.path.exists())
        self.assertEqual(self.manage('list')['rules'], [])
        self.assertFalse(self.path.parent.exists())

    def test_approved_rule_detects_recurrence_and_can_be_replaced_and_forgotten(self):
        self.manage('add', rule=self.rule, approve=True)
        self.assertEqual(len(self.manage('list')['rules']), 1)
        self.assertNotIn('Sample size changed.', self.path.read_text())
        for field in self.scope:
            other = {**self.scope, field: 'th' if field == 'language' else 'another'}
            self.assertEqual(manage(self.root, other, 'list')['rules'], [])
        report = audit(self.root, self.scope, self.docs)
        self.assertEqual(report['findings'][0]['location'], 'main:line 1')
        self.assertTrue(report['regressions'][0]['triggered'])
        self.manage(
            'update',
            rule={**self.rule, 'kind': 'preserve', 'term': 'threshold', 'replacement': None},
            approve=True,
        )
        self.assertEqual(
            audit(self.root, self.scope, self.docs)['findings'][0]['code'], 'PREFERENCE_PRESERVE'
        )
        self.manage('forget', rule_id='label', approve=True)
        self.assertEqual(self.manage('list')['rules'], [])
        self.assertNotIn('threshold', self.path.read_text())

    def test_duplicate_or_unknown_rule_cannot_clobber_history(self):
        self.manage('add', rule=self.rule, approve=True)
        old = self.path.read_bytes()
        for action, kwargs in [
            ('add', dict(rule=self.rule)),
            ('update', dict(rule={**self.rule, 'id': 'other'})),
            ('forget', dict(rule_id='other')),
        ]:
            with self.assertRaises(ValueError):
                self.manage(action, approve=True, **kwargs)
        self.assertEqual(self.path.read_bytes(), old)

    def test_no_global_regex_or_suppression_options(self):
        for invalid in (
            dict(kind='hide'),
            dict(reason=''),
            dict(regex='.*'),
            dict(replacement='sample size'),
        ):
            with self.assertRaises(ValueError):
                self.manage('add', rule={**self.rule, **invalid}, approve=True)

    def test_corrupt_or_concurrent_store_not_overwritten(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b'{}')
        with self.assertRaises(ValueError):
            self.manage('add', rule=self.rule, approve=True)
        self.assertEqual(self.path.read_bytes(), b'{}')
        self.path.unlink()
        self.path.with_suffix('.lock').touch()
        with self.assertRaises((OSError, ValueError)):
            self.manage('add', rule=self.rule, approve=True)
        self.assertFalse(self.path.exists())

    def test_other_author_records_survive_forget(self):
        scope = {**self.scope, 'author': 'two'}
        self.manage('add', rule=self.rule, approve=True)
        manage(self.root, scope, 'add', rule=self.rule, approve=True)
        self.manage('forget', rule_id='label', approve=True)
        self.assertEqual(len(manage(self.root, scope, 'list')['rules']), 1)
