import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.documents import read_documents
from rh3.evidence import audit


class LineageTests(unittest.TestCase):
    def test_same_document_via_an_alias_is_not_independent_support(self):
        self.docs = read_documents(
            [
                dict(id='a', role='paper', path='data/test.md'),
                dict(id='b', role='source', path=r'data\test.md'),
            ],
            lambda _: b'Same text.',
        )
        self.spec = dict(
            nodes=[
                dict(id='obs', kind='observation', document='b', line=1),
                dict(id='claim', kind='claim', document='a', line=1, depends_on=['obs']),
            ],
        )
        self.assertIn('EVIDENCE_SELF_SUPPORT', {item['code'] for item in self.report()['findings']})

    def test_self_support_and_stale_anchor_propagate_to_summary_without_exporting_text(self):
        self.nodes[0] = dict(id='source', kind='raw', document='paper', line=1)
        report = self.report()
        locations = {f['location'] for f in report['findings'] if f['code'] == 'EVIDENCE_SELF_SUPPORT'}
        self.assertIn('claim', locations)
        self.assertIn('summary', report['impact']['claim'])
        self.assertNotIn('The median was 9.', json.dumps(report))
        self.nodes[0]['line'] = 99
        report = self.report()
        codes = {item['code'] for item in report['findings']}
        self.assertTrue({'EVIDENCE_LOCATOR', 'EVIDENCE_UNBACKED'} <= codes)
        self.assertIn('summary', report['impact']['source'])

    def test_whole_draft_is_not_independent_source_by_path(self):
        self.nodes[0]['path'] = 'report.md'
        self.assertIn('EVIDENCE_SELF_SUPPORT', {item['code'] for item in self.report()['findings']})

    def test_locator_must_not_match_the_end_of_another_number(self):
        self.docs['paper'].text = 'We dropped 13 records.\nThis is limited to one cohort.'
        self.nodes[5]['contains'] = '3 records'
        self.assertIn('EVIDENCE_LOCATOR', {item['code'] for item in self.report()['findings']})

    def test_blank_document_line_is_not_provenance(self):
        self.docs['paper'].text += '\n   \n'
        self.nodes[0] = dict(id='source', kind='raw', document='paper', line=3)
        codes = {r['code'] for r in self.report()['findings']}
        self.assertTrue({'EVIDENCE_LOCATOR', 'EVIDENCE_UNBACKED'} <= codes)

    def setUp(self):
        self.data = {
            'raw.csv': b'n\n9\n',
            'math.py': b'raise Exception("must not execute")',
            'report.md': b'The median was 9.\nThis is limited to one cohort.',
        }
        self.docs = read_documents([dict(id='paper', role='paper', path='report.md')], self.data.__getitem__)
        self.nodes = [
            dict(id='source', kind='raw', path='raw.csv'),
            dict(id='code', kind='code', path='math.py'),
            dict(id='estimate', kind='derived', method='median', depends_on=['source', 'code']),
            dict(id='table', kind='table', depends_on=['estimate'], document='paper', line=1),
            dict(id='figure', kind='figure', depends_on=['estimate'], document='paper', line=1),
            dict(
                id='claim',
                kind='claim',
                depends_on=['table', 'figure'],
                document='paper',
                line=1,
                contains='9',
            ),
            dict(id='limit', kind='discussion', depends_on=['claim'], document='paper', line=2),
            dict(id='summary', kind='abstract', depends_on=['limit'], document='paper', line=2),
        ]
        self.spec = {'nodes': self.nodes}

    def report(self):
        return audit(self.spec, self.data.__getitem__, self.docs)

    def test_lineage_is_transitive_and_declaration_is_not_proof(self):
        report = self.report()
        self.assertEqual(report['findings'], [])
        self.assertEqual(set(report['ancestors']['summary']), {x['id'] for x in self.nodes[:-1]})
        self.assertIn('"source" -> "estimate"', report['dot'])
        self.assertIn('declared', report['limits'][0])

    def test_sha_change_reaches_dependent_claims_but_not_unrelated_code(self):
        self.nodes[0]['sha256'] = hashlib.sha256(self.data['raw.csv']).hexdigest()
        self.data['raw.csv'] += b'7\n'
        report = self.report()
        self.assertIn('EVIDENCE_HASH', {item['code'] for item in report['findings']})
        self.assertEqual(
            set(report['impact']['source']), {'estimate', 'table', 'figure', 'claim', 'limit', 'summary'}
        )

    def test_snapshot_detects_estimator_switch_without_byte_change(self):
        self.spec['previous'] = self.report()['snapshot']
        self.assertEqual(self.report()['impact'], {})
        self.nodes[2]['method'] = 'mean'
        self.assertIn('summary', self.report()['impact']['estimate'])
        self.assertNotIn('source', self.report()['impact'])

    def test_deleted_edge_or_node_still_propagates(self):
        self.data['prior.json'] = json.dumps(self.report()['snapshot']).encode()
        self.spec['previous'] = 'prior.json'
        self.nodes.pop(4)
        self.nodes[4]['depends_on'] = ['table']
        self.assertIn('summary', self.report()['impact']['figure'])

    def test_hash_only_declared_line_not_an_unrelated_text_change(self):
        self.spec['previous'] = self.report()['snapshot']
        self.docs['paper'].text = 'The median was 9.\nNew boundary.'
        changed = self.report()['impact']
        self.assertIn('limit', changed)
        self.assertNotIn('claim', changed)

    def test_cycles_dangling_edges_and_unbacked_claims(self):
        self.nodes[2]['depends_on'] = ['table', 'missing']
        codes = {item['code'] for item in self.report()['findings']}
        self.assertTrue({'EVIDENCE_CYCLE', 'EVIDENCE_MISSING_LINK', 'EVIDENCE_UNBACKED'} <= codes)

    def test_claim_anchor_drift_invalidates_summary(self):
        self.nodes[5]['contains'] = '10'
        report = self.report()
        self.assertTrue(any(f['code'] == 'EVIDENCE_LOCATOR' for f in report['findings']))
        self.assertIn('summary', report['impact']['claim'])

    def test_no_duplicate_unknown_or_malformed_nodes(self):
        for extra in (
            self.nodes[0],
            {},
            dict(id='ok', kind='unsupported'),
            dict(id='a', kind='raw', sha256='abc'),
            dict(id='b', kind='code', document='paper', line=False),
            dict(id='c', kind='raw', path='raw.csv', extra=True),
        ):
            self.spec['nodes'] = self.nodes + [extra]
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.report()

    def test_no_code_only_provenance_for_claim(self):
        self.nodes[2]['depends_on'] = ['code']
        self.assertIn('EVIDENCE_UNBACKED', {row['code'] for row in self.report()['findings']})

    def test_non_numeric_source_and_explicit_change(self):
        self.nodes[0]['kind'] = 'literature'
        self.spec['changed'] = ['source']
        self.assertIn('claim', self.report()['impact']['source'])
        self.assertNotIn('EVIDENCE_UNBACKED', {row['code'] for row in self.report()['findings']})
