"""End-to-end tests use temporary directories and the packaged synthetic cases."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/publication_audit.py'
DEMO = ROOT / 'examples/v3'


class PipelineTests(unittest.TestCase):
    def test_audit_exposes_only_file_and_metadata_options(self):
        help_text = self.execute('audit', '--help').stdout
        options = {line.split()[0] for line in help_text.splitlines() if line.strip().startswith('--')}
        self.assertEqual(options, {'--demo', '--before', '--report-dir', '--json',
                                   '--fail-on-findings', '--lookup-dois'})

    def test_previous_version_is_not_independent_evidence(self):
        self.draft.write_text('The sample included 10 sites.', encoding='utf-8')
        (self.tmp / 'old.md').write_text('A single site.', encoding='utf-8')
        (self.tmp / 'copy.md').write_text(' A single site.\n', encoding='utf-8')
        documents = [dict(id='paper', role='paper', path='paper.md', before='old.md'),
                     dict(id='copy', role='source', path='copy.md')]
        nodes = [dict(id='obs', kind='observation', document='copy', line=1),
                 dict(id='claim', kind='claim', document='paper', line=1, depends_on=['obs'])]
        path = self.configure(documents=documents, evidence=dict(nodes=nodes, model_review=True))
        report = json.loads(self.execute(path, '--json', status=2).stdout)
        self.assertTrue(report['incomplete'])
        self.assertEqual(report['modules']['evidence']['model_review']['unbound'], ['claim'])

    def test_model_review_binds_claim_and_source_without_overriding_local_checks(self):
        source = 'Six observations in one sample [1].'
        claim = 'All 10 studies establish a causal effect [2].'
        self.draft.write_text(source + '\n' + claim, encoding='utf-8')
        (self.tmp / 'old.md').write_text(source + '\n' + claim.replace('[2]', '[1]'), encoding='utf-8')
        nodes = [
            dict(id='sample', kind='observation', document='paper', line=1),
            dict(id='result', kind='claim', document='paper', line=2, depends_on=['sample']),
        ]
        config = dict(nodes=nodes, model_review=True)
        documents = [dict(id='paper', role='paper', path='paper.md', before='old.md')]
        folder = self.tmp / 'packet'
        path = self.configure(evidence=config, documents=documents)
        first = self.execute(path, '--json', '--report-dir', folder, status=2)
        self.assertTrue(json.loads(first.stdout)['incomplete'])
        packet = json.loads((folder / 'model-review.json').read_bytes())
        self.assertEqual(packet['claims']['result']['text'], claim)
        self.assertEqual(packet['sources']['sample']['text'], source)
        config['model_review'] = 'reply.json'
        path = self.configure(evidence=config, documents=documents)

        def check(status=0, **updates):
            row = dict(
                id='result', claim=claim, sources=['sample'], verdict='overclaim', reason='Limited sample.'
            )
            row.update(updates)
            reply = dict(packet_sha256=packet['packet_sha256'], reviews=[row])
            (self.tmp / 'reply.json').write_text(json.dumps(reply), encoding='utf-8')
            return self.execute(path, '--json', status=status)

        self.assertIn('MODEL_OVERCLAIM', check().stdout)
        ok = json.loads(check(verdict='supported').stdout)
        self.assertTrue(any('CITATION' in f['code'] for f in ok['findings']))
        self.assertFalse(ok['ready_to_submit'])
        for change in (
            dict(claim=claim.replace('10', '100')),
            dict(claim=claim.replace('[2]', '[1]')),
            dict(sources=['wrong']),
            dict(rewrite='new'),
            dict(verdict='accept'),
        ):
            self.assertIn('incomplete:', check(2, **change).stderr.lower())
        self.assertEqual(self.draft.read_text(encoding='utf-8'), source + '\n' + claim)
        self.draft.write_text(source.replace('Six', 'Ten') + '\n' + claim, encoding='utf-8')
        self.assertIn('stale', check(2).stderr.lower())

    def test_equal_counts_block_a_directional_claim_in_json_and_html(self):
        self.draft.write_text(
            '# Results\nAfter practice, 2 of 4 people finished. After rest, 2 of 4 people finished.\n'
            '# Conclusion\nMore people finished after practice.',
            encoding='utf-8',
        )
        folder = self.tmp / 'comparison'
        out = self.execute(self.configure(), '--json', '--fail-on-findings', '--report-dir', folder, status=1)
        report = json.loads(out.stdout)
        self.assertEqual(report['status'], 'blocked')
        check = report['modules']['story']['count_comparisons'][0]
        self.assertEqual(check['counts'], [2, 2])
        self.assertEqual(check['status'], 'conflict')
        self.assertIn('line 4', check['answer'])
        self.assertIn('line 2', check['support'][0])
        self.assertIn('STORY_COUNT_CONFLICT', (folder / 'index.html').read_text(encoding='utf-8'))

    def test_thai_controls_and_evidence_jump_only_with_available_tables(self):
        for source, demo in [('--demo', True), (self.draft, False)]:
            dest = self.tmp / ('with' if demo else 'without')
            self.execute(source, '--report-dir', dest)
            page = (dest / 'index.html').read_text(encoding='utf-8')
            self.assertEqual('href="#evidence"' in page, demo)
            self.assertEqual('id="evidence"' in page, demo)
            self.assertIn('data-aria-th="ค้นหาข้อสังเกต"', page)
            for term in ('วิธีวิจัย', 'สถิติ', 'การทำซ้ำ', 'บรรณาธิการ', 'ผู้เชี่ยวชาญ'):
                self.assertIn(term, page)

    def test_dossier_includes_actual_recomputations_and_impact(self):
        folder = self.tmp / 'dossier'
        self.execute('--demo', '--report-dir', folder)
        html = (folder / 'index.html').read_text(encoding='utf-8')
        for text in (
            'Recomputed values',
            'Source impact',
            'Study changes',
            'Synthetic example',
            '75 %',
            '80 %',
            'methods_or_limitations',
            'chart-routing.svg',
        ):
            self.assertIn(text, html)

    def test_global_locks_apply_to_compression(self):
        self.draft.write_bytes((DEMO / 'paper.md').read_bytes())
        voice = dict(document='paper', compression=dict(target_words=100, emit_candidate=True))
        path = self.configure(voice=voice, locked_terms=['timed each item'])
        out = self.tmp / 'locks'
        self.execute(path, '--report-dir', out)
        if (out / 'compressed.md').exists():
            self.assertEqual((out / 'compressed.md').read_text(encoding='utf-8').count('timed each item'), 2)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.spec = self.tmp / 'test.json'
        self.draft = self.tmp / 'paper.md'
        self.draft.write_bytes(b'The error rate rose by 12%.\n')

    def execute(self, *args, status=0):
        proc = subprocess.run(
            [sys.executable, '-B', str(SCRIPT), *map(str, args)],
            capture_output=True,
            cwd=self.tmp,
            timeout=45,
            text=True,
            encoding='utf-8',
            env={**os.environ, 'PYTHONUTF8': '1'},
        )
        self.assertEqual(proc.returncode, status, proc.stderr[:800] + proc.stdout[:800])
        self.assertNotIn('Traceback', proc.stderr)
        return proc

    def configure(self, **fields):
        config = {
            'schema_version': 1,
            'documents': [{'id': 'paper', 'role': 'paper', 'path': 'paper.md'}],
            **fields,
        }
        self.spec.write_text(json.dumps(config), encoding='utf-8')
        return self.spec

    def test_demo_runnable_offline_outputs_and_no_write_by_default(self):
        before = set(self.tmp.iterdir())
        report = json.loads(self.execute('--demo', '--json').stdout)
        self.assertEqual(before, set(self.tmp.iterdir()))
        self.assertEqual(report['version'], '3.4.0')
        self.assertEqual(len(report['reviewers']), 10)
        self.assertEqual(report['status'], 'blocked')
        self.assertFalse(report['ready_to_submit'])
        self.assertEqual(report['modules']['literature']['contacted_dois'], [])
        self.assertFalse(report['incomplete'])
        self.assertIn('paper.md', report['inputs_sha256'])
        self.assertIn('paper', report['modules']['story']['document'])
        codes = {item['code'] for item in report['findings']}
        self.assertTrue(
            {
                'NUMBER_MISMATCH',
                'VISUAL_CAPTION_VALUE',
                'CITATION_CONFLICT',
                'VENUE_DISCLOSURE',
                'INCIDENT_OMITTED',
                'REBUTTAL_CONFLICT',
                'FACT_SOURCE_CONFLICT',
                'IMPACT_RECHECK',
            }
            <= codes,
            codes,
        )
        self.execute('--demo', '--lookup-dois', status=2)
        self.execute('--demo', '--fail-on-findings', status=1)

    def test_dossier_and_no_clobber(self):
        out = self.tmp / 'report'
        self.execute('--demo', '--report-dir', out)
        expected = {
            'report.json',
            'review.md',
            'index.html',
            'lineage.dot',
            'snapshot.json',
            'response.txt',
            'revision.diff',
            'chart-routing.svg',
        }
        self.assertTrue(expected <= {p.name for p in out.iterdir()})
        html = (out / 'index.html').read_text(encoding='utf-8')
        self.assertIn('Content-Security-Policy', html)
        self.assertIn('INCIDENT_OMITTED', html)
        self.assertIn('VER', (out / 'review.md').read_text(encoding='utf-8').upper())
        before = {p.name: p.read_bytes() for p in out.iterdir()}
        self.execute('--demo', '--report-dir', out, status=2)
        self.assertEqual(before, {p.name: p.read_bytes() for p in out.iterdir()})

    def test_single_document_pair_locations_and_exit_codes(self):
        old = self.tmp / 'old.md'
        old.write_bytes(self.draft.read_bytes().replace(b'rose', b'fell'))
        report = json.loads(
            self.execute(self.draft, '--before', old, '--json', '--fail-on-findings', status=1).stdout
        )
        self.assertIn('DIRECTION_CHANGED', {f['code'] for f in report['findings']})
        self.assertIn('evidence', report['not_checked'])
        self.assertNotIn('quant', report['modules'])
        self.assertEqual(self.draft.read_bytes(), b'The error rate rose by 12%.\n')

    def test_malformed_or_absent_data_and_no_silent_optional_module(self):
        for fields in (
            {'schema_version': True},
            {'evidnce': {}},
            {'quant': 'absent.json'},
            {'quant': '../wrong.json'},
            {'documents': []},
            {'learning': 'true'},
            {'consistency': {'metrics': None}},
            {'locked_terms': 'not a list'},
        ):
            with self.subTest(fields=fields):
                self.execute(self.configure(**fields), status=2)
        self.draft.write_text('```\nOpen code', encoding='utf-8')
        report = json.loads(self.execute(self.draft, '--json', status=2).stdout)
        self.assertEqual(report['status'], 'incomplete')

    def test_reject_unrelated_voice_profile_before_reading_samples(self):
        scope = dict(project='test', author='alice', language='en')
        voice = {
            'document': 'paper',
            'voice': {
                'scope': {**scope, 'author': 'mallory'},
                'samples': [{'path': 'missing', 'approved': True}],
            },
        }
        result = self.execute(self.configure(scope=scope, voice=voice), status=2)
        self.assertIn('scope', result.stderr.lower())
        self.assertNotIn('missing', result.stderr)

    def test_escape_private_text_in_local_report(self):
        self.draft.write_text(
            '# <script>alert(1)</script>\nThe rate was 5%.\nThe rate was 6%.', encoding='utf-8'
        )
        out = self.tmp / 'html'
        self.execute(self.draft, '--report-dir', out)
        self.assertNotIn('<script>alert(1)</script>', (out / 'index.html').read_text(encoding='utf-8'))

    def test_legacy_checks_still_callable(self):
        self.spec.with_name('record.json').write_text('{}', encoding='utf-8')
        result = self.execute(
            self.configure(
                record={'path': 'record.json', 'candidate': 'paper.md'},
                figures={'schema_version': 1, 'figures': []},
            ),
            '--json',
            status=2,
        )
        report = json.loads(result.stdout)
        self.assertIn('FIGURES_REQUIRED', {f['code'] for f in report['findings']})
        self.assertEqual(report['status'], 'incomplete')

    def test_humanizer_modes_command(self):
        source = DEMO / 'style.txt'
        result = self.execute('humanize', source)
        self.assertTrue(result.stdout.startswith('We used a sorting tray to route items.'))
        self.assertNotIn('line 1', result.stdout)
        self.assertIn('line 1', self.execute('humanize', source, '--mode', 'edits').stdout)
        self.assertIn('VOICE_V5_', self.execute('humanize', source, '--mode', 'review').stdout)

    def test_proposal_checks_cli_and_project(self):
        self.draft.write_text(
            'Aim 1: Develop a model.\nAim 2 depends on the success of Aim 1.', encoding='utf-8'
        )
        original = self.draft.read_bytes()
        self.assertNotIn('ACADEMIC_AIM', self.execute('humanize', self.draft, '--mode', 'review').stdout)
        output = self.execute('humanize', self.draft, '--genre', 'proposal', '--mode', 'review').stdout
        doc = dict(id='plan', role='proposal', path='paper.md')
        report = json.loads(self.execute(self.configure(documents=[doc]), '--json').stdout)
        for n, code in enumerate(('ACADEMIC_AIM', 'ACADEMIC_DEPENDENCY'), 1):
            self.assertIn(f'prose:line {n}: {code}', output)
            finding = next(f for f in report['findings'] if f['code'] == code)
            self.assertEqual(finding['location'], f'plan:line {n}')
            self.assertEqual(finding['severity'], 'suggestion')
        self.assertEqual(original, self.draft.read_bytes())
        self.execute('humanize', self.draft, '--genre', 'other', status=2)

    def test_approved_project_rules_roundtrip(self):
        rule = self.tmp / 'rule.json'
        rule.write_text(
            json.dumps(dict(id='rate', kind='avoid', term='error rate', reason='Use a specific label.'))
        )
        self.configure(scope=dict(project='test', author='alice', language='en'), learning=True)
        self.execute('rules', 'add', self.spec, rule, status=2)
        self.execute('rules', 'add', self.spec, rule, '--approve')
        self.assertIn('PREFERENCE_AVOID', self.execute(self.spec, '--json').stdout)
        self.assertIn('rate', self.execute('rules', 'list', self.spec).stdout)
        self.execute('rules', 'forget', self.spec, 'rate', '--approve')
        self.assertNotIn('PREFERENCE_AVOID', self.execute(self.spec, '--json').stdout)

    def test_blind_trial_cli_with_synthetic_ratings(self):
        out = self.tmp / 'trial'
        self.execute('benchmark', 'prepare', DEMO / 'benchmark.json', '--seed', '42', '--out', out)
        self.assertTrue((out / 'ratings-template.json').is_file())
        report = json.loads(
            self.execute(
                'benchmark', 'score', out / 'blind.json', out / 'key.json', DEMO / 'benchmark-ratings.json'
            ).stdout
        )
        self.assertTrue(report['synthetic'])
        self.assertTrue(report['coverage']['complete'])
        self.assertEqual(len(report['methods']), 3)
        self.execute('benchmark', 'prepare', DEMO / 'benchmark.json', '--out', out, status=2)

    def test_comparative_regression_suite(self):
        data = json.loads(self.execute('benchmark', 'regression').stdout)
        self.assertEqual(data['cases'], 24)
        self.assertEqual(data['v3']['misses'] + data['v3']['false_alarms'], 0)
        self.assertGreaterEqual(data['v2.5']['misses'], 9)
