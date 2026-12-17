"""Small synthetic publication records. No network or private inputs required."""

from copy import deepcopy
from http.client import HTTPException
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3 import literature
from rh3.literature_crossref import lookup
from rh3.literature_text import contains

ROOT = Path(__file__).resolve().parents[1]


def record(**kwargs):
    message = {
        'DOI': '10.0000/Example',
        'title': ['A pilot study'],
        'author': [{'family': 'Sample'}],
        'issued': {'date-parts': [[2019]]},
        'published-print': {'date-parts': [[2020, 2]]},
    }
    return json.dumps({'status': 'ok', 'message-type': 'work', 'message': {**message, **kwargs}}).encode()


class Literature(unittest.TestCase):
    def test_numeric_locator_keeps_the_comparator(self):
        for prefix in ('< ', '≤\t', '≥  ', '− ', '1', '0.'):
            self.assertFalse(contains(prefix + '5% failed', '5% failed'))
        self.assertTrue(contains('< 5% failed. Then 5% failed.', '5% failed'))
        self.assertTrue(contains('We found ≤ 5% failed.', '≤ 5% failed'))

    def test_never_match_a_suffix_of_a_decimal_or_signed_quantity(self):
        text = '5% of samples failed'
        self.citation.update(claim=text, quote=text)
        for prefix in ['2.', '1,', '-', '−', '<', '≤', '0.0', '1/']:
            self.files['paper'] = f'Introduction\n{text} [1].'.encode()
            self.files['passage'] = f'Results\n{prefix}{text}.'.encode()
            with self.subTest(prefix=prefix):
                self.assertIn('CITATION_PASSAGE', self.run_audit())
            self.files['paper'] = f'Introduction\n{prefix}{text} [1].'.encode()
            self.files['passage'] = f'Results\n{text}.'.encode()
            with self.subTest(prefix=prefix, side='claim'):
                self.assertIn('CITATION_ATTACHMENT', self.run_audit())

    def test_naked_word_or_wrong_year_cannot_stand_in_for_citation(self):
        for marker in ['samples', 'failed', '(Sample, 2021)', '(Other, 2020)']:
            claim = '5% of samples failed'
            self.citation.update(marker=marker, claim=claim, quote=claim)
            self.files['paper'] = f'Introduction\n{claim} {marker}.'.encode()
            self.files['passage'] = f'Results\n{claim}.'.encode()
            with self.subTest(marker=marker):
                self.assertIn('CITATION_ATTACHMENT', self.run_audit())

    def setUp(self):
        self.files = {
            'paper': (
                '# Introduction\nDelay fell by 10% [1].\nWe study rural buses.\n'
                '## References\n[1] Sample. A pilot study. 2020. doi:10.0000/Example.\n'
            ).encode(),
            'passage': b'Urban buses.\nDelay fell by 10%.\nDelay rose by 10%.\n',
            'snapshot': record(),
        }
        self.source = dict(
            id='1',
            title='A pilot study',
            year=2020,
            first_author='Sample',
            path='passage',
            access='full_text',
            doi='https://doi.org/10.0000/EXAMPLE',
            crossref='snapshot',
        )
        self.citation = dict(
            source='1',
            line=2,
            claim='Delay fell by 10%',
            locator='Results, p. 2',
            lines=[2, 2],
            quote='Delay fell by 10%.',
        )
        self.spec = dict(manuscript='paper', sources=[self.source], citations=[self.citation])

    def run_audit(self, online=False):
        before = deepcopy(self.spec)
        self.result = literature.audit(self.spec, self.files.__getitem__, online)
        self.assertEqual(self.spec, before)
        self.assertEqual(self.result, json.loads(json.dumps(self.result, allow_nan=False)))
        for row in self.result['findings']:
            for key in ('code', 'severity', 'location', 'message', 'action'):
                self.assertTrue(row[key])
        return {row['code'] for row in self.result['findings']}

    @patch('rh3.literature_crossref.HTTPSConnection')
    def test_exact_passage_and_print_year_offline(self, client):
        self.assertEqual(self.run_audit(), set())
        client.assert_not_called()
        self.assertEqual(self.result['contacted_dois'], [])
        self.assertEqual(self.result['citations'][0]['status'], 'literal_overlap')
        self.assertEqual(self.result['sources']['1']['snapshot'], 'matched')
        self.assertNotIn('Delay fell', json.dumps(self.result))

    def test_citation_points_to_wrong_source_span(self):
        self.citation['lines'] = [3, 3]
        self.assertIn('CITATION_PASSAGE', self.run_audit())
        self.citation.update(lines=[1, 500], quote='Urban buses.')
        self.assertIn('CITATION_PASSAGE', self.run_audit())
        self.assertEqual(self.result['citations'][0]['status'], 'unverified')

    def test_detect_claim_drift_against_selected_evidence_only(self):
        for claim, quote in (
            ('Delay rose by 10%', 'Delay fell by 10%'),
            ('Delay fell by 20%', 'Delay fell by 10%'),
            ('Delay fell by 10%', 'Delay fell by 10 percentage points'),
            ('Power was 5 W', 'Power was 5 kW'),
            ('There were 12 subjects', 'There were 12 events'),
            ('Delay caused errors', 'Delay was correlated with errors'),
            ('X was significant', 'X was not significant'),
            ('เวลาลดลง 12%', 'เวลาเพิ่มขึ้น 12%'),
            ('เวลาลดลง 12%', 'เวลาลดลง 10%'),
            ('คิวทำให้เกิดข้อผิดพลาด', 'คิวสัมพันธ์กับข้อผิดพลาด'),
        ):
            with self.subTest(quote=quote, claim=claim):
                self.citation.update(claim=claim, quote=quote, lines=[1, 1])
                self.files['passage'] = quote.encode()
                self.files['paper'] = f'# Intro\n{claim} [1].'.encode()
                self.assertIn('CITATION_CONFLICT', self.run_audit())
                self.assertEqual(self.result['citations'][0]['status'], 'conflict')

    def test_manual_paraphrase_review(self):
        self.files['passage'] = b'\nWaiting time declined by 10%.\n'
        self.citation['quote'] = 'Waiting time declined by 10%.'
        self.assertIn('CITATION_PARAPHRASE', self.run_audit())
        self.assertNotIn('CITATION_CONFLICT', self.run_audit())

    def test_cannot_treat_metadata_as_claim_support(self):
        for access in ('metadata_only', 'unavailable'):
            self.source['access'] = access
            self.assertIn('CITATION_ACCESS', self.run_audit())
            self.assertEqual(self.result['citations'][0]['status'], 'unverified')
        self.source['access'] = 'abstract_only'
        self.assertIn('CITATION_ABSTRACT', self.run_audit())
        del self.source['path']
        self.assertIn('CITATION_ACCESS', self.run_audit())

    def test_line_marker_and_source_attachment_are_required(self):
        self.citation['line'] = 3
        self.assertTrue({'CITATION_ATTACHMENT', 'CITATION_EVIDENCE'} <= self.run_audit())
        self.citation.update(line=2, claim='Delay rose by 50%')
        self.assertIn('CITATION_ATTACHMENT', self.run_audit())
        del self.citation['locator']
        self.assertIn('CITATION_LOCATOR', self.run_audit())

    def test_register_reconciliation_missing_and_orphan_entries(self):
        self.files['paper'] = b'Other [2,4-6].\nReferences\n[2] Other\n[2] Other\n[8] Unused\n'
        self.spec['citations'] = []
        codes = self.run_audit()
        self.assertTrue(
            {
                'CITATION_ORPHAN',
                'CITATION_UNKNOWN',
                'CITATION_BIB_MISSING',
                'CITATION_BIB_DUPLICATE',
                'CITATION_BIB_UNCITED',
            }
            <= codes
        )
        self.assertEqual(self.result['cited'], ['2', '4', '5', '6'])

    def test_bib_metadata_drift_and_duplicate_doi(self):
        self.files['paper'] = self.files['paper'].replace(
            b'A pilot study. 2020. doi:10.0000/Example', b'The wrong paper. 2018. doi:10.0000/ExampleOne'
        )
        self.spec['sources'].append({**self.source, 'id': '3'})
        codes = self.run_audit()
        self.assertTrue({'CITATION_BIB_METADATA', 'CITATION_DUPLICATE_DOI'} <= codes)

    def test_explicit_year_style_and_structured_markers_skip_links_and_code(self):
        self.files['paper'] = (
            '[8](https://example.invalid)\nDelay fell by 10% (Sample, 2020).\n'
            '[@a; @b] \\citep{c,d}\n~~~\n[9]\n~~~\n'
        ).encode()
        self.citation['marker'] = '(Sample, 2020)'
        self.run_audit()
        self.assertEqual(set(self.result['cited']), set('1abcd'))
        self.assertEqual(self.result['citations'][0]['status'], 'literal_overlap')

    def test_explicit_marker_cannot_reassign_a_structured_key(self):
        self.files['paper'] = self.files['paper'].replace(b'10% [1]', b'10% [2]')
        self.citation['marker'] = '[2]'
        self.assertIn('CITATION_ATTACHMENT', self.run_audit())
        self.assertEqual(self.result['citations'][0]['status'], 'unverified')

    def test_evidence_span_is_bounded_and_claim_does_not_match_partial_word(self):
        self.citation['claim'] = 'Delay fel'
        self.assertIn('CITATION_ATTACHMENT', self.run_audit())
        self.citation['claim'] = 'Delay fell by 10%'
        self.files['passage'] += b'extra\n' * 100
        self.citation['lines'] = [1, 101]
        self.assertIn('CITATION_PASSAGE', self.run_audit())

    def test_no_attempt_to_read_source_without_access(self):
        del self.files['passage']
        self.source.update(access='metadata_only')
        self.assertIn('CITATION_ACCESS', self.run_audit())

    def test_crossref_mismatch_retraction_and_notice_direction(self):
        self.files['snapshot'] = record(
            title=['Other work'],
            author=[{'family': 'Different'}],
            **{'updated-by': [{'type': 'retraction', 'DOI': '10.0000/notice'}]},
        )
        codes = self.run_audit()
        self.assertTrue({'CITATION_METADATA', 'CITATION_RETRACTED'} <= codes)
        self.assertEqual(self.result['sources']['1']['snapshot'], 'mismatch')
        self.files['snapshot'] = record(**{'update-to': [{'type': 'retraction'}]})
        self.assertNotIn('CITATION_RETRACTED', self.run_audit())
        self.assertIn('CITATION_NOTICE', self.run_audit())
        self.files['snapshot'] = record(**{'updated-by': [{'type': 'correction'}]})
        self.assertIn('CITATION_UPDATED', self.run_audit())
        self.files['snapshot'] = record(DOI='10.0000/other', **{'updated-by': [{'type': 'retraction'}]})
        self.assertNotIn('CITATION_RETRACTED', self.run_audit())
        self.assertIn('CITATION_METADATA', self.run_audit())

    def test_registry_absent_and_unusable(self):
        del self.source['crossref']
        self.assertIn('CITATION_METADATA_PENDING', self.run_audit())
        self.source['crossref'] = 'snapshot'
        for data in (
            b'<html>',
            b'[]',
            record(title=None),
            record(author=[{}]),
            record(**{'updated-by': [None]}),
        ):
            with self.subTest(data=data):
                self.files['snapshot'] = data
                self.assertIn('CITATION_METADATA_PENDING', self.run_audit())

    def test_malformed_sibling_does_not_suppress_a_retraction(self):
        self.files['snapshot'] = record(**{'updated-by': [None, {'type': 'retraction'}]})
        self.assertTrue({'CITATION_METADATA_PENDING', 'CITATION_RETRACTED'} <= self.run_audit())

    def test_bibliography_not_silently_checked_when_missing(self):
        self.files['paper'] = b'# Intro\nDelay fell by 10% [1].'
        self.assertIn('CITATION_BIB_UNPARSED', self.run_audit())

    @patch('rh3.literature_crossref.HTTPSConnection')
    def test_deduplicated_lookup_fixed_https_no_manuscript(self, client):
        response = client.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = record()
        self.spec['sources'].append({**self.source, 'id': '3'})
        self.run_audit(online=True)
        self.assertEqual(self.result['contacted_dois'], ['10.0000/example'])
        self.assertEqual(self.result['sources']['1']['online'], 'matched')
        self.assertEqual(client.call_count, 1)
        self.assertEqual(client.call_args.args[0], 'api.crossref.org')
        request = client.return_value.request
        self.assertEqual(request.call_args.args, ('GET', '/works/10.0000/example'))
        self.assertNotIn('Delay', str(request.call_args))
        self.assertNotIn('Authorization', str(request.call_args))
        client.return_value.close.assert_called_once()

    @patch('rh3.literature_crossref.HTTPSConnection')
    def test_reject_unsafe_or_malformed_doi(self, client):
        for doi in (
            'http://not-official/10.0000/x',
            '10.1234/../x',
            '10.1234/a?secret',
            '10.1234/b#t',
            '10.1234/a%2Fb',
            '10.1234/a\nsecret',
            'x',
            None,
        ):
            with self.subTest(doi=doi), self.assertRaises(ValueError):
                lookup(doi)
        client.assert_not_called()

    @patch('rh3.literature_crossref.HTTPSConnection')
    def test_offline_first_and_invalid_config_does_not_send_valid_doi(self, client):
        self.spec['sources'].append({**self.source, 'id': 'x', 'doi': '10.1234/one?text=hello'})
        self.source['doi'] = 'bad'
        self.assertIn('CITATION_DOI', self.run_audit(online=True))
        self.source['doi'] = '10.0000/base'
        self.citation['line'] = True
        with self.assertRaises(ValueError):
            self.run_audit(online=True)
        client.assert_not_called()

    @patch('rh3.literature_crossref.HTTPSConnection')
    def test_redirect_throttle_oversize_invalid_json_and_connection_error(self, client):
        response = client.return_value.getresponse.return_value
        self.spec['sources'].append({**self.source, 'id': '3', 'doi': '10.0000/other'})
        for status in (301, 307, 403, 429, 500):
            with self.subTest(status=status):
                client.reset_mock()
                response.status = status
                self.assertIn('CITATION_LOOKUP_UNAVAILABLE', self.run_audit(online=True))
                self.assertEqual(client.call_count, 1)
                self.assertEqual(self.result['sources']['3']['online'], 'skipped')
                response.read.assert_not_called()
        self.spec['sources'].pop()
        response.status = 200
        for data in (b'{}' + b' ' * 2_000_000, b'invalid', TimeoutError(), HTTPException()):
            with self.subTest(kind=type(data)):
                response.read.side_effect = [data]
                self.assertIn('CITATION_LOOKUP_UNAVAILABLE', self.run_audit(online=True))

    def test_feature_matrix_reports_closest_and_missing_not_difference(self):
        self.files['other'] = b'Rural buses, weekdays.'
        self.spec['sources'].append({**self.source, 'id': '2', 'path': 'other'})
        self.spec['contribution'] = {
            'claim': 'We study rural buses.',
            'features': {'site': 'rural', 'vehicle': 'buses', 'duration': '10 days'},
            'comparators': [
                {
                    'source': '1',
                    'lines': [1, 1],
                    'locator': 'p. 1',
                    'features': {'site': 'urban', 'vehicle': 'buses', 'duration': '1 day'},
                },
                {
                    'source': '2',
                    'lines': [1, 1],
                    'locator': 'p. 1',
                    'features': {'site': 'rural', 'vehicle': 'buses'},
                },
            ],
        }
        codes = self.run_audit()
        self.assertIn('NOVELTY_EVIDENCE', codes)
        self.assertIn('NOVELTY_NO_DIFFERENCE', codes)
        self.assertEqual(self.result['novelty']['closest'], ['2'])
        row = self.result['novelty']['rows'][0]
        self.assertEqual(row['same'], ['vehicle'])
        self.assertEqual(row['different'], ['site'])
        self.assertEqual(row['unknown'], ['duration'])

    def test_priority_claim_and_missing_comparator(self):
        self.spec['contribution'] = {
            'claim': 'The first study of buses.',
            'features': {'topic': 'buses'},
            'comparators': [],
        }
        self.assertTrue({'NOVELTY_PRIORITY', 'NOVELTY_CLAIM', 'NOVELTY_COMPARATORS'} <= self.run_audit())

    def test_comparison_not_anchored_by_mentions_elsewhere(self):
        self.spec['contribution'] = {
            'claim': 'We study rural buses.',
            'features': {'site': 'urban', 'vehicle': 'buses'},
            'comparators': [
                {'source': '1', 'features': {'site': 'urban'}, 'locator': 'p. 1', 'lines': [1, 1]}
            ],
        }
        self.files['paper'] = self.files['paper'].replace(b'Introduction', b'Introduction\nUrban buses.')
        self.run_audit()
        self.assertEqual(self.result['novelty']['rows'][0]['unknown'], ['site', 'vehicle'])

    def venue(self):
        self.files['policy'] = (
            'Main track\nMaximum 20 words. Maximum 6 pages.\nOnly PDF.\n'
            'Double-blind review.\nTopics: buses or trains.\n'
            'Disclosures: Funding.\nSections: Introduction.\n'
        ).encode()
        rules = {
            'max_words': (2, 20),
            'max_pages': (2, 6),
            'formats': (3, ['PDF']),
            'anonymous': (4, True),
            'topics': (5, ['buses', 'trains']),
            'disclosures': (6, ['Funding']),
            'required_sections': (7, ['Introduction']),
        }
        self.spec['venue'] = {
            'url': 'https://venue.example.org/authors',
            'checked_on': '2026-01-22',
            'snapshot': 'policy',
            'locator': 'Main track',
            'rules': {k: {'line': line, 'value': value} for k, (line, value) in rules.items()},
            'submission': {
                'pages': 7,
                'format': 'DOCX',
                'topics': ['trucks'],
                'identity_markers': ['Private Name'],
            },
        }
        return self.spec['venue']

    def test_venue_actual_text_limits_and_disclosure(self):
        self.venue()
        self.files['paper'] += b'\nPrivate Name\n'
        codes = self.run_audit()
        self.assertTrue(
            {'VENUE_PAGES', 'VENUE_FORMAT', 'VENUE_SCOPE', 'VENUE_ANONYMITY', 'VENUE_DISCLOSURE'} <= codes
        )
        self.assertNotIn('VENUE_SECTION', codes)
        self.assertNotIn('Private Name', json.dumps(self.result))
        self.assertLessEqual(self.result['venue']['body_words'], 20)

    def test_venue_pending_limits_and_bad_rule_snapshot(self):
        venue = self.venue()
        del venue['submission']['pages']
        venue['rules']['max_words']['value'] = 150
        venue['rules']['anonymous']['line'] = 1
        venue['locator'] = 'Other track'
        self.assertTrue({'VENUE_LOCATOR', 'VENUE_RULE', 'VENUE_MEASUREMENT'} <= self.run_audit())

    def test_wrong_unit_and_substrings_not_accepted_as_policy_matches(self):
        venue = self.venue()
        venue['rules']['max_pages']['value'] = 20
        venue['rules']['topics']['value'] = ['AI']
        self.assertIn('VENUE_RULE', self.run_audit())
        self.assertTrue({'max_pages', 'topics'} <= set(self.result['venue']['not_applied']))

    def test_venue_only_does_not_audit_an_undeclared_bibliography(self):
        venue = self.venue()
        self.spec = {'manuscript': 'paper', 'venue': venue}
        self.assertFalse(any(c.startswith('CITATION') for c in self.run_audit()))

    def test_venue_report_body_only_and_narrower_rules(self):
        venue = self.venue()
        self.files['paper'] = self.files['paper'].replace(
            b'## References', b'# Funding\nNo funding.\n' + b'Long ' * 21 + b'\n## References'
        )
        venue['submission'].update(pages=6, format='pdf', topics=['buses'])
        codes = self.run_audit()
        self.assertIn('VENUE_WORDS', codes)
        self.assertFalse(
            {
                'VENUE_PAGES',
                'VENUE_FORMAT',
                'VENUE_SCOPE',
                'VENUE_ANONYMITY',
                'VENUE_DISCLOSURE',
                'VENUE_SECTION',
                'VENUE_RULE',
            }
            & codes
        )

    def test_reject_bad_types_and_unknown_fields(self):
        self.venue()
        for data in (
            None,
            {},
            {'online': True},
            {'sources': [None]},
            {'manuscript': []},
            {**self.spec, 'sources': [self.source] * 2},
            {**self.spec, 'citations': [{**self.citation, 'lines': [[2], 2]}]},
            {**self.spec, 'contribution': {'features': []}},
            {**self.spec, 'venue': {'url': ['bad']}},
            {**self.spec, 'venue': {**self.spec['venue'], 'checked_on': 'bad date'}},
            {**self.spec, 'venue': {**self.spec['venue'], 'rules': {'max_letters': {}}}},
        ):
            with self.subTest(spec=data), self.assertRaises(ValueError):
                literature.audit(data, self.files.__getitem__)

    def test_demo_uses_real_synthetic_assets(self):
        root = ROOT / 'examples' / 'v3'
        self.spec = json.loads((root / 'literature.json').read_bytes())
        self.files = {p.name: p.read_bytes() for p in root.glob('literature-*') if p.is_file()}
        codes = self.run_audit()
        self.assertTrue({'CITATION_CONFLICT', 'VENUE_DISCLOSURE', 'NOVELTY_PRIORITY'} <= codes)
        self.assertTrue(self.result['novelty']['closest'])


if __name__ == '__main__':
    unittest.main()
