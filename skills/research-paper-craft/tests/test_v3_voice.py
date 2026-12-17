"""Scoped, consent-gated descriptive style and conservative text compression."""

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3 import voice
from rh3.core import sha
from rh3.documents import Document, read_documents

ROOT = Path(__file__).resolve().parents[1]

SCOPE = dict(project='sorting', author='demo', language='en')


def document(text, path='draft.md'):
    labels = [f'line {n + 1}' for n, _ in enumerate(text.splitlines())]
    return Document('paper', 'manuscript', path, text, labels)


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.scope = dict(SCOPE)
        self.sample = {'path': 'style.txt', 'approved': True, 'scope': dict(SCOPE)}
        self.spec = {
            'document': 'paper',
            'voice': {'scope': self.scope, 'samples': [self.sample], 'terms': ['boxes']},
        }
        self.files = {'style.txt': b'We sort boxes. Boxes were sorted.\n\nHowever, we may need boxes.'}
        self.log = []
        self.doc = document('We label boxes. We sort boxes.\n\nThe queue is recorded.')

    def audit(self):
        def read_bytes(path):
            self.log.append(path)
            return self.files[path]

        before, spec = deepcopy(self.doc), deepcopy(self.spec)
        self.result = voice.audit(self.spec, read_bytes, {'paper': self.doc})
        self.assertEqual(before, self.doc)
        self.assertEqual(spec, self.spec)
        self.assertEqual(self.result, json.loads(json.dumps(self.result, allow_nan=False)))
        self.profile = self.result['voice']
        self.plan = self.result['compression']
        self.renders = self.result['renders']
        return {row['code'] for row in self.result['findings']}

    def compress(self, text, path='draft.md', **kwargs):
        self.doc = document(text, path)
        self.spec = {'document': 'paper', 'compression': kwargs}
        return self.audit()

    def test_descriptive_profile_term_counts_rates_and_length_distribution(self):
        self.audit()
        self.assertEqual(self.log, ['style.txt'])
        data = self.profile['baseline']
        self.assertEqual(data['sentences']['n'], 3)
        self.assertEqual(data['sentences']['median'], 3)
        self.assertEqual(data['paragraphs']['n'], 2)
        self.assertEqual(data['paragraphs']['max'], 6)
        self.assertEqual(data['term_counts'], [2])
        rate = data['rates_per_100_sentences']
        self.assertAlmostEqual(rate['passive_proxy'], 33.33, places=2)
        self.assertAlmostEqual(rate['hedge'], 33.33, places=2)
        self.assertAlmostEqual(rate['transition'], 33.33, places=2)
        self.assertEqual(rate['informal_proxy'], 0)
        self.assertAlmostEqual(self.profile['delta']['rate_points']['hedge'], -33.33, places=2)
        self.assertNotIn('need boxes', json.dumps(self.result))
        self.assertEqual(self.renders, {})

    def test_no_consent_or_wrong_scope_no_reads(self):
        samples = self.spec['voice']['samples'] = []
        for approved in (False, 'yes', 1, None):
            samples.append({**self.sample, 'approved': approved, 'path': '../outside.txt'})
        samples.append({'path': 'x.txt'})
        for key, value in (('author', 'other'), ('project', 'other'), ('language', 'th')):
            samples.append({**self.sample, 'scope': {**SCOPE, key: value}})
        samples.append({'path': 'x.txt', 'approved': True})
        codes = self.audit()
        self.assertEqual(self.log, [])
        self.assertTrue({'VOICE_APPROVAL', 'VOICE_SCOPE', 'VOICE_NO_BASELINE'} <= codes)
        self.assertIsNone(self.profile['baseline'])
        self.assertIsNone(self.profile['delta'])

    def test_pin_failure_duplicate_content_and_self_reference(self):
        self.files['copy.txt'] = self.files['style.txt']
        self.files['current.txt'] = self.doc.text.encode()
        self.spec['voice']['samples'].extend(
            [
                {**self.sample, 'path': 'copy.txt'},
                {**self.sample, 'sha256': '0' * 64},
                {**self.sample, 'path': self.doc.path},
                {**self.sample, 'path': 'current.txt'},
            ]
        )
        self.sample['sha256'] = sha(self.files['style.txt'])
        codes = self.audit()
        self.assertNotIn(self.doc.path, self.log)
        self.assertEqual(self.profile['samples_accepted'], 1)
        self.assertEqual(self.profile['samples_skipped'], 4)
        self.assertTrue({'VOICE_DIGEST', 'VOICE_DUPLICATE', 'VOICE_CURRENT'} <= codes)

    def test_mixed_language_and_nonprose_skip(self):
        self.files['thai.txt'] = 'นี่เป็นตัวอย่างภาษาไทย'.encode()
        self.files['code.txt'] = b'---\nitem: metadata\n---\n# Title\n~~~\nDo not copy.\n~~~'
        self.spec['voice']['samples'] = [
            {**self.sample, 'path': 'thai.txt'},
            {**self.sample, 'path': 'code.txt'},
        ]
        self.assertTrue({'VOICE_LANGUAGE', 'VOICE_NO_PROSE', 'VOICE_NO_BASELINE'} <= self.audit())

    def test_metrics_exclude_quotes_code_captions_and_references(self):
        self.files['style.txt'] = (
            b'# Title\nWe sort boxes.\n\n> Quote with boxes\n'
            b'Fig. 1. More boxes.\n~~~python\nprint("boxes")\n~~~\n'
            b'## References\n[1] More boxes.'
        )
        self.audit()
        self.assertEqual(self.profile['baseline']['term_counts'], [1])
        self.assertEqual(self.profile['baseline']['sentences']['n'], 1)

    def test_thai_explicit_units_and_markers(self):
        self.scope['language'] = self.sample['scope']['language'] = 'th'
        self.files['style.txt'] = 'อย่างไรก็ตาม เราอาจพบรอย\n\nรายการถูกบันทึก'.encode()
        self.doc = document('เราตรวจรายการ\n\nเราอาจพบปัญหา')
        self.audit()
        self.assertEqual(self.profile['length_unit'], 'nonspace_codepoints')
        rates = self.profile['baseline']['rates_per_100_sentences']
        self.assertEqual(rates['passive_proxy'], 50.0)
        self.assertEqual(rates['hedge'], 50.0)
        self.assertEqual(rates['transition'], 50.0)

    def test_ranking_and_no_candidate_or_private_text_by_default(self):
        text = 'It is worth noting that the sorter checks labels.\n\nWe scan boxes. We scan boxes.'
        self.compress(text, target_words=8)
        self.assertEqual(self.renders, {})
        self.assertEqual([s['kind'] for s in self.plan['suggestions']], ['duplicate', 'preamble'])
        self.assertEqual(self.plan['planned_units'], 7)
        self.assertNotIn('sorter checks', json.dumps(self.result))

    def test_opt_in_edit_and_diff_keep_newlines_and_original(self):
        text = 'We scan boxes. We scan boxes.\r\n\r\nWe move boxes.'
        self.compress(text, target_words=6, emit_candidate=True)
        self.assertEqual(self.renders['compressed.md'], 'We scan boxes.\r\n\r\nWe move boxes.')
        self.assertIn('-We scan boxes. We scan boxes.', self.renders['compression.diff'])
        self.assertEqual(self.plan['candidate_units'], 6)
        self.assertEqual(self.plan['source_sha256'], sha(text.encode()))
        self.assertEqual(self.plan['candidate_sha256'], sha(self.renders['compressed.md'].encode()))
        self.assertEqual(self.doc.text, text)

    def test_stop_after_budget_no_global_shortening(self):
        text = 'It is worth noting that the sorter stores labels.\n\nWe scan boxes. We scan boxes.'
        self.compress(text, target_words=12, emit_candidate=True)
        self.assertEqual(self.renders['compressed.md'], text[:-15])
        self.assertEqual(self.plan['candidate_units'], 12)
        self.compress(text, target_words=100, emit_candidate=True)
        self.assertEqual(self.plan['status'], 'within_budget')
        self.assertFalse(self.renders)

    def test_multiline_duplicate_and_verbose_purpose(self):
        text = 'We sort boxes.\nWe sort boxes.\n\nIn order to group boxes, we sort by label.\n'
        self.compress(text, 'draft.txt', target_words=10, emit_candidate=True)
        self.assertEqual(
            self.renders['compressed.txt'], 'We sort boxes.\n\nTo group boxes, we sort by label.\n'
        )

    def test_opaque_inputs_suggestions_only(self):
        for path in ('draft.docx', 'paper.pdf', 'notes.tex', 'slides.pptx'):
            with self.subTest(path=path):
                codes = self.compress(
                    'We sort boxes. We sort boxes.', path, target_words=3, emit_candidate=True
                )
                self.assertIn('COMPRESSION_FORMAT', codes)
                self.assertFalse(self.renders)

    def test_partial_budget_does_not_delete_core_evidence(self):
        text = (
            'We scan boxes. We scan boxes.\n\nThe error rate rose by 20% [1].\n\n'
            'The result was not significant. The sample was small.'
        )
        codes = self.compress(text, target_words=1, emit_candidate=True)
        self.assertIn('COMPRESSION_SHORTFALL', codes)
        self.assertEqual(self.renders['compressed.md'], text.replace('We scan boxes. ', '', 1))

    def test_protected_paragraphs_never_rewritten(self):
        examples = (
            'The delay fell by 10%.',
            'The devices used different versions.',
            'The pipeline failed.',
            'The groups differed.',
            'The test was not significant.',
            'We excluded records.',
            'We limit conclusions to the sample.',
            'We assume independent runs.',
            'The grant funded travel.',
            'We disclosed the protocol.',
            'The trial ran before calibration.',
            'We obtained consent.',
            'See the finding [a].',
            'We compare x = y.',
            'We used “the route”.',
            'We retain LabelOne.',
            'ผลการทดสอบไม่แตกต่างกัน',
            'เราเก็บข้อมูลเฉพาะกลุ่ม',
            'แอปคนละเวอร์ชัน',
        )
        for sentence in examples:
            with self.subTest(sentence=sentence):
                text = f'We scan boxes. We scan boxes.\n{sentence}'
                self.compress(text, target_words=1, protected_terms=['LabelOne'], emit_candidate=True)
                self.assertFalse(self.renders, sentence)
        for heading in (
            '## Results',
            '## Limitations',
            '## Funding',
            '## References',
            '~~~',
            '# Ethics',
            '# ข้อจำกัด',
        ):
            with self.subTest(heading=heading):
                self.compress(
                    f'{heading}\n\nWe scan boxes. We scan boxes.', target_words=1, emit_candidate=True
                )
                self.assertFalse(self.renders)

    def test_pages_are_budget_only_never_a_rendered_guarantee(self):
        text = 'We scan boxes. We scan boxes.'
        codes = self.compress(text, target_pages=1, current_pages=2, emit_candidate=True)
        self.assertIn('COMPRESSION_LAYOUT', codes)
        self.assertEqual(self.plan['target_units'], 3)
        self.assertEqual(self.plan['candidate_units'], 3)
        self.assertNotIn('candidate_pages', self.plan)
        codes = self.compress(text, target_pages=1, emit_candidate=True)
        self.assertIn('COMPRESSION_PAGES', codes)
        self.assertFalse(self.renders)

    def test_thai_does_not_claim_word_count(self):
        text = 'เป็นที่น่าสังเกตว่าเราตรวจป้ายทุกกล่อง'
        codes = self.compress(text, language='th', target_words=1, emit_candidate=True)
        self.assertIn('COMPRESSION_TOKENIZATION', codes)
        self.assertFalse(self.renders)
        self.compress(text, language='th', target_characters=20, emit_candidate=True)
        self.assertEqual(self.renders['compressed.md'], 'เราตรวจป้ายทุกกล่อง')
        self.assertEqual(self.plan['length_unit'], 'nonspace_codepoints')

    @patch('rh3.voice.compare', return_value={'findings': [{'code': 'LOCKED_TERM_CHANGED'}]})
    def test_semantic_alarms_withhold_outputs(self, compare):
        codes = self.compress('We scan boxes. We scan boxes.', target_words=3, emit_candidate=True)
        self.assertIn('COMPRESSION_WITHHELD', codes)
        self.assertFalse(self.renders)
        self.assertEqual(self.plan['status'], 'withheld')
        compare.assert_called_once()

    def test_multiline_quotes_code_and_plain_section_headings(self):
        sentence = 'We scan boxes. We scan boxes.'
        for text in (
            'He said "\n\n' + sentence + '\n\n"',
            'Results\n\n' + sentence,
            '2. Limitations\n\n' + sentence,
            'ข้อจำกัด\n\n' + sentence,
            '    ' + sentence,
            '<pre>\n\n' + sentence + '\n\n</pre>',
            '\\[\n\n' + sentence + '\n\n\\]',
            '# Ethics\n## Procedure\n\n' + sentence,
            '# Acknowledgments\n\n' + sentence,
            '~~~text\n' + sentence + '\n~~~',
            '---\nnotes: |\n    ' + sentence + '\n---',
            '<!-- \n\n' + sentence + '\n\n -->',
            'Instructions: Repeat this procedure.\n' + sentence,
        ):
            with self.subTest(text=text):
                self.compress(text, target_words=1, emit_candidate=True)
                self.assertFalse(self.renders)

    def test_pin_only_on_approved_samples_and_no_textual_output(self):
        self.sample['sha256'] = '0' * 64
        self.assertIn('VOICE_DIGEST', self.audit())
        self.assertEqual(self.log, ['style.txt'])
        self.assertIsNone(self.profile['baseline'])
        self.assertNotIn('style.txt', json.dumps(self.result))

    def test_thai_english_override_does_not_silently_pass(self):
        codes = self.compress('ภาษาไทยมักไม่เว้นวรรคระหว่างคำ', language='en', target_words=1)
        self.assertIn('COMPRESSION_LANGUAGE', codes)
        self.assertNotEqual(self.plan['status'], 'within_budget')

    def test_no_cross_block_or_casefold_deduplication(self):
        for text in (
            'We sort boxes.\n\nWe sort boxes.',
            'We sorted boxes. We sorted boxes?',
            'We store labels. We store Labels.',
            'We store labels. We store routes.',
            'Repeat the procedure. Repeat the procedure.',
        ):
            with self.subTest(text=text):
                self.compress(text, target_words=1, emit_candidate=True)
                self.assertFalse(self.renders)

    def test_no_compression_in_multiline_quotes(self):
        for left, right in (("'", "'"), ('‘', '’'), ('<blockquote>', '</blockquote>')):
            text = f'The manual reads {left}Start here.\n\nWe sort boxes. We sort boxes.\n\nThen stop.{right}'
            self.compress(text, target_words=1, emit_candidate=True)
            self.assertFalse(self.renders)

    def test_project_locks_protect_the_whole_paragraph(self):
        spec = {'document': 'paper', 'compression': {'target_words': 3, 'emit_candidate': True}}
        doc = document('We sort boxes. We sort boxes.')
        result = voice.audit(spec, self.files.__getitem__, {'paper': doc}, locked_terms=['sort boxes'])
        self.assertEqual(result['compression']['suggestions'], [])
        self.assertEqual(result['renders'], {})

    def test_diff_no_newline_and_rerun(self):
        text = 'We sort boxes. We sort boxes. We sort boxes.'
        self.compress(text, target_words=3, emit_candidate=True)
        self.assertEqual(self.renders['compressed.md'], 'We sort boxes.')
        self.assertEqual(self.renders['compression.diff'].count('No newline at end of file'), 2)
        self.compress(self.renders['compressed.md'], target_words=3, emit_candidate=True)
        self.assertFalse(self.renders)

    def test_invalid_configs_and_integrity_types(self):
        for spec in (
            {},
            {'document': 'unknown', 'compression': {'target_words': 3}},
            {'document': 'paper', 'voice': {'scope': {}, 'samples': []}},
            {'document': 'paper', 'voice': {'scope': SCOPE, 'samples': [None]}},
            {'document': 'paper', 'compression': {}},
            {'document': 'paper', 'compression': {'target_words': False}},
            {'document': 'paper', 'compression': {'target_words': 1, 'emit_candidate': 1}},
        ):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                voice.audit(spec, self.files.__getitem__, {'paper': self.doc})

    def test_demo_records_are_runnable(self):
        root = ROOT / 'examples' / 'v3'
        spec = json.loads((root / 'voice.json').read_bytes())

        def read_bytes(path):
            return (root / path).read_bytes()

        docs = read_documents([{'id': 'paper', 'path': 'paper.md', 'role': 'manuscript'}], read_bytes)
        result = voice.audit(spec, read_bytes, docs)
        self.assertGreater(result['voice']['samples_accepted'], 0)
        self.assertGreater(result['compression']['source_units'], result['compression']['candidate_units'])
        self.assertIn('compression.diff', result['renders'])


if __name__ == '__main__':
    unittest.main()
