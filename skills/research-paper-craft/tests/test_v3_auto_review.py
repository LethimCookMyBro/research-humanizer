"""Exercise automatic reviews without a daemon, API token, or manuscript."""

from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3 import pipeline
from rh3.core import Files

S = Path(__file__).resolve().parents[1]


def answer(verdict='supported'):
    return dict(verdict=verdict, reason='Only one site.', source='s1', quote='one site')


class AutoReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.paper = self.base / 'draft.md'
        self.paper.write_text('We observed one site [1].', encoding='utf8')
        self.source = self.base / 'data.txt'
        self.source.write_text('We observed one site [1] in June.', encoding='utf8')
        self.spec = dict(schema_version=1, documents=[dict(id='d', role='paper', path='draft.md')])

    def audit(self, sources=('data.txt',)):
        report, renders = pipeline.run(self.spec, Files(self.base), auto_model='qwen3:8b', sources=sources)
        self.assertNotIn('model-review.json', renders)
        self.assertFalse(report['ready_to_submit'])
        return report, report['modules']['evidence']['model_review']

    def test_python_first_and_no_outputs_or_source_edit(self):
        self.spec['documents'][0]['before'] = 'old.md'
        (self.base / 'old.md').write_text('We observed 20 sites [2].', encoding='utf8')
        before = {p: p.read_bytes() for p in self.base.iterdir()}
        with patch('rh3.local_model.review', return_value=answer()) as call:
            report, summary = self.audit()
        self.assertEqual(call.call_count, 1)
        self.assertEqual(call.call_args.args[1], self.paper.read_text())
        self.assertEqual(call.call_args.args[2], {'s1': self.source.read_text()})
        self.assertEqual(summary['status'], 'reviewed')
        self.assertTrue({'CITATION_CHANGED', 'NUMBER_CHANGED'} <= {i['code'] for i in report['findings']})
        self.assertEqual(before, {p: p.read_bytes() for p in self.base.iterdir()})

    def test_no_source_never_counts_as_evidence(self):
        with patch(
            'rh3.local_model.review',
            return_value=dict(verdict='insufficient', reason='No logs.', source='', quote=''),
        ) as call:
            report, summary = self.audit(())
        self.assertFalse(call.call_args.args[2])
        self.assertTrue(report['incomplete'])
        self.assertEqual(summary['status'], 'partial')
        with self.assertRaises(ValueError):
            self.audit(('draft.md',))

    def test_changed_source_invalidates_completed_verdict(self):
        def change(*args):
            self.source.write_text('Changed', encoding='utf8')
            return answer()

        with patch('rh3.local_model.review', side_effect=change):
            report, summary = self.audit()
        self.assertTrue(report['incomplete'])
        self.assertFalse(summary['reviews'])
        self.assertIn('MODEL_STALE', {f['code'] for f in report['findings']})

    def test_unavailable_model_keeps_python_findings(self):
        self.paper.write_text('We observed 4 of 5 (90%).', encoding='utf8')
        with patch('rh3.local_model.review', side_effect=ValueError('private contents')):
            report, summary = self.audit()
        self.assertTrue(report['incomplete'])
        self.assertFalse(summary['reviews'])
        self.assertNotIn('private contents', str(report))
        self.assertTrue(any(f['module'] == 'prose_numbers' for f in report['findings']))

    def test_graph_uses_only_bound_lines_and_runs_again(self):
        path = S / 'examples/v3/model-review'
        spec = json.loads((path / 'project.json').read_bytes())
        spec['evidence']['model_review'] = 'old-reply.json'

        def vote(model, claim, sources):
            key = next(iter(sources))
            return dict(answer('overclaim'), source=key, quote=sources[key])

        with patch('rh3.local_model.review', side_effect=vote) as call:
            for _ in range(2):
                r, files = pipeline.run(spec, Files(path), auto_model='qwen3:8b')
                self.assertEqual(len([i for i in r['findings'] if i['code'] == 'MODEL_OVERCLAIM']), 4)
                self.assertFalse(r['incomplete'])
                self.assertNotIn('model-review.json', files)
            self.assertEqual(call.call_count, 8)
            self.assertEqual(list(call.call_args_list[0].args[2]), ['s1'])

    def test_no_network_for_default_audit_or_project_switch(self):
        with patch('rh3.local_model.review') as call:
            pipeline.run(self.spec, Files(self.base))
            with self.assertRaises(ValueError):
                pipeline.run(dict(self.spec, auto_model='qwen3:8b'), Files(self.base))
            call.assert_not_called()

    def test_unavailable_stops_retries_but_not_later_numeric_checks(self):
        from rh3.local_model import Unavailable

        self.paper.write_text('First line.\nThe second line has 55 records.', encoding='utf8')
        with patch('rh3.local_model.review', side_effect=Unavailable('not available')) as call:
            report, summary = self.audit()
        self.assertEqual(call.call_count, 1)
        self.assertEqual(summary['eligible'], 2)
        self.assertEqual(summary['status'], 'partial')
        self.assertTrue(
            {'MODEL_UNAVAILABLE', 'MODEL_NUMBER_CHECK'} <= {f['code'] for f in report['findings']}
        )

    def test_scope_limit_never_becomes_full_coverage(self):
        self.paper.write_text('A test.\n' * 101, encoding='utf8')
        with patch('rh3.local_model.review', return_value=answer()) as call:
            report, summary = self.audit()
        self.assertEqual(call.call_count, 100)
        self.assertEqual(summary['eligible'], 101)
        self.assertTrue(report['incomplete'])

    def test_bad_verdict_does_not_skip_next_claim_or_python(self):
        self.paper.write_text('The first case.\nWe observed 17 sites [5].', encoding='utf8')
        self.source.write_text('We observed one site.', encoding='utf8')
        with patch('rh3.local_model.review', side_effect=[ValueError('sensitive'), answer()]) as call:
            report, summary = self.audit()
        self.assertEqual(call.call_count, 2)
        self.assertEqual(summary['reviews'][0]['location'], 'd:line 2')
        self.assertTrue(
            {'MODEL_INVALID', 'MODEL_NUMBER_CHECK', 'MODEL_CITATION_CHECK'}
            <= {f['code'] for f in report['findings']}
        )
        self.assertTrue(report['incomplete'])

    def test_before_is_not_evidence_even_when_loaded_as_another_document(self):
        self.spec['documents'][0]['before'] = 'data.txt'
        self.spec['documents'].append(dict(id='old', role='source', path='data.txt'))
        self.spec['evidence'] = dict(
            nodes=[
                dict(id='obs', kind='observation', document='old', line=1),
                dict(id='claim', kind='claim', document='d', line=1, depends_on=['obs']),
            ]
        )
        with patch('rh3.local_model.review') as call:
            report, summary = self.audit(())
        call.assert_not_called()
        self.assertEqual(summary['unbound'], ['claim'])
        self.assertTrue(report['incomplete'])

    def test_model_prose_and_quotes_are_escaped_in_dossier(self):
        from rh3 import reports

        with patch(
            'rh3.local_model.review', return_value=dict(answer(), reason='<script>untrusted</script>')
        ):
            report, _ = self.audit()
        html = reports.dashboard(report)
        self.assertIn('Local evidence review', html)
        self.assertIn('data.txt', html)
        self.assertIn('&lt;script&gt;untrusted', html)
        self.assertNotIn('<script>untrusted', html)
        self.assertIn('one site', reports.markdown(report))
