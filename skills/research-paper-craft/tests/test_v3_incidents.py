"""Ordinary housekeeping is not a loophole to suppress consequential deviations."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.documents import read_documents
from rh3.incidents import audit, ASPECTS


class IncidentTests(unittest.TestCase):
    def test_contradictory_or_incomplete_evidence_keeps_conflict_open(self):
        self.row.update(
            kind='version',
            tool='Sorter',
            versions=['1.3', '1.4'],
            evidence=[dict(path='log.txt', line=1, contains='Sorter')],
        )
        self.data['log.txt'] = b'Sorter v1.3 and v1.4 used different clocks.'
        self.assertIn('INCIDENT_UNRESOLVED', self.codes())
        self.assertIn('VERSION_CONFLICT', self.codes())
        self.row['assessment']['measurement'] = 'material'
        self.assertIn('VERSION_CONFLICT', self.codes())
        self.assertIn('INCIDENT_OMITTED', self.codes())
        self.assertIn('not been resolved', self.audit()['events'][0]['wording'])

    def test_response_cannot_hide_an_exclusion_under_housekeeping(self):
        self.row['response'] = 'We excluded the affected measurements.'
        self.assertEqual(self.audit()['events'][0]['route'], 'resolve_impact')

    def test_compound_build_names_and_missing_versions(self):
        self.docs.pop('sup')
        for text in (
            'Logger builds 1.1 and 1.2 were used.',
            'Sorter v1.3 and v1.4.',
            'Sorter เวอร์ชั่น 1.3 และ 1.4',
        ):
            self.docs['main'].text = text
            with self.subTest(text=text):
                self.assertIn('VERSION_CONFLICT', self.codes())
        self.docs['main'].before = 'The study used Sorter v1.2.'
        self.docs['main'].text = 'The study used a program.'
        self.assertIn('VERSION_REMOVED', self.codes())

    def test_trivial_anchor_is_not_assessment_evidence(self):
        self.row.update(evidence=[dict(path='log.txt', line=1, contains='.')])
        self.assertNotEqual(self.audit()['events'][0]['route'], 'internal_note')

    def test_pair_tool_and_version_in_evidence(self):
        self.row.update(
            kind='version',
            tool='Sorter',
            versions=['1.3', '1.4'],
            evidence=[dict(path='log.txt', line=1, contains='Sorter')],
        )
        for line, safe in [
            ('Sorter 1.3 and Other 1.4 matched.', False),
            ('Sorter v1.3 and Other-Sorter v1.4 matched.', False),
            ('Sorter v1.3 and Other.Sorter v1.4 matched.', False),
            ('Sorter v1.3 and Other+Sorter v1.4 matched.', False),
            ('Sorter v1.3 and v1.4 matched.', True),
            ('Sorter 1.3 and 1.4 matched.', True),
            ('Sorter v1.3 and Sorter v1.4 matched.', True),
            ('Sorter 1.30 and 1.4 matched.', False),
            ('Sorter 1.3 and 1.4-beta matched.', False),
        ]:
            self.data['log.txt'] = line.encode()
            with self.subTest(line=line):
                self.assertEqual(self.audit()['events'][0]['route'] == 'internal_note', safe)

    def setUp(self):
        self.data = {
            'main.md': b'The study used Sorter v1.3.\nTwo builds used different clocks.',
            'extra.md': b'The study used Sorter v1.4.',
            'log.txt': b'Label change only.\nAll replayed values matched.\nTwo records were lost.',
        }
        self.docs = read_documents(
            [
                dict(id='main', role='paper', path='main.md'),
                dict(id='sup', role='supplement', path='extra.md'),
            ],
            self.data.__getitem__,
        )
        self.row = dict(
            id='label',
            kind='editorial',
            summary='The title was aligned.',
            assessment={key: 'none' for key in ASPECTS},
            reviewed=True,
            evidence=[dict(path='log.txt', line=2, contains='replayed values matched')],
        )
        self.spec = {'events': [self.row]}

    def audit(self):
        return audit(self.spec, self.data.__getitem__, self.docs)

    def codes(self):
        return {r['code'] for r in self.audit()['findings']}

    def test_verified_unrelated_event_has_no_manuscript_wording(self):
        result = self.audit()['events'][0]
        self.assertEqual(result['route'], 'internal_note')
        self.assertIsNone(result['wording'])
        self.assertEqual(len(result['evidence_sha256'][0]), 64)

    def test_unbound_versions_detected_even_without_supplied_log(self):
        self.spec = {}
        self.assertIn('VERSION_CONFLICT', self.codes())

    def test_version_mismatch_resolves_only_with_evidence_covering_both_versions(self):
        self.row.update(kind='version', tool='Sorter', versions=['1.3', '1.4'])
        self.assertNotEqual(self.audit()['events'][0]['route'], 'internal_note')
        self.data['log.txt'] += b'\nSorter 1.3 and 1.4 replay results matched.'
        self.row['evidence'].append(dict(path='log.txt', line=4, contains='1.3 and 1.4'))
        self.assertEqual(self.audit()['events'][0]['route'], 'internal_note')
        self.assertNotIn('VERSION_CONFLICT', self.codes())

    def test_unknown_or_non_reviewed_never_routes_to_internal(self):
        for change in (
            dict(assessment={}),
            dict(assessment={'protocol': 'unknown'}),
            dict(reviewed=False),
            dict(evidence=[]),
            dict(evidence=[dict(path='log.txt', line=1, contains='missing')]),
        ):
            self.spec['events'] = [dict(self.row, **change)]
            self.assertEqual(self.audit()['events'][0]['route'], 'resolve_impact')

    def test_cannot_clear_an_exclusion_by_claiming_no_effect(self):
        for change in (
            dict(kind='exclusion'),
            dict(summary='Two records were lost.'),
            dict(evidence=[dict(path='log.txt', line=3, contains='records were lost')]),
        ):
            self.spec['events'] = [dict(self.row, **change)]
            self.assertNotEqual(self.audit()['events'][0]['route'], 'internal_note')

    def test_material_requires_verifiable_location_no_claim_of_acceptance(self):
        self.row.update(
            summary='Two builds used different clocks.', effect='This changes timestamp comparability.'
        )
        self.row['assessment']['measurement'] = 'material'
        item = self.audit()['events'][0]
        self.assertEqual(item['route'], 'methods_or_limitations')
        self.assertIn('timestamp comparability', item['wording'])
        self.assertIn('INCIDENT_OMITTED', self.codes())
        self.row['reported'] = dict(document='main', line=2, contains='Two builds used different clocks.')
        self.assertNotIn('INCIDENT_OMITTED', self.codes())
        self.assertIn('INCIDENT_REVIEW', self.codes())
        self.row['reported']['line'] = 1
        self.assertIn('INCIDENT_OMITTED', self.codes())

    def test_removed_version_still_considered(self):
        self.docs.pop('sup')
        self.docs['main'].before = 'The study used Sorter version 1.2.'
        self.assertIn('VERSION_CONFLICT', self.codes())

    def test_thai_versions_and_uncertainty(self):
        self.docs['main'].text = 'ใช้ Sorter เวอร์ชัน 1.2'
        self.spec['language'] = 'th'
        self.row['assessment']['measurement'] = 'unknown'
        self.assertIn('VERSION_CONFLICT', self.codes())
        self.assertIn('ผลกระทบ', self.audit()['events'][0]['wording'])

    def test_malformed(self):
        for change in (
            dict(reviewed='false'),
            dict(kind='wrong'),
            dict(assessment={'x': 'none'}),
            dict(assessment={'analysis': 'ignore'}),
            dict(kind='version', tool='X', versions=['1']),
        ):
            self.spec['events'] = [dict(self.row, **change)]
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.audit()
