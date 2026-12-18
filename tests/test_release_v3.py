"""v3 package and provenance contracts, not claims about human editing quality."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import hashlib
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/research-paper-craft/scripts'))
import publication_audit
from rh3 import benchmark, pipeline
from rh3.core import load_json
from rh3.humanize import inspect_style

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / 'skills/research-paper-craft'


class PublicationReleaseTests(unittest.TestCase):
    def test_artifact_and_tool_versions_agree(self):
        self.assertEqual((ROOT / 'VERSION').read_text().strip(), pipeline.VERSION)
        self.assertIn(
            'publication_audit.py', (ROOT / 'commands/publication-audit.md').read_text(encoding='utf-8')
        )
        self.assertIn('v3-guide.md', (S / 'SKILL.md').read_text(encoding='utf-8'))

    def test_skill_reviews_in_session_without_a_model_runner(self):
        routes = [S / 'SKILL.md', S / 'references/v3-guide.md', S / 'references/v3-model-review.md',
                  ROOT / 'commands/publication-audit.md', ROOT / 'commands/research-full.md']
        for path in routes:
            with self.subTest(path=path.name):
                text = path.read_text(encoding='utf-8')
                self.assertIn('current session', text)
        core = routes[0].read_text(encoding='utf-8')
        self.assertIn('without Python', core)
        self.assertIn('Never call another model', core)
        for task in ('Trace each question', 'Read the actual plot', 'Split reviewer requests'):
            self.assertIn(task, core)

    def test_first_reader_routes_and_proof(self):
        core = (S / 'SKILL.md').read_text(encoding='utf-8')
        for rule in range(57, 62):
            self.assertIn(f'R{rule}', core)
        self.assertIn('v3-model-review.md#first-reader-check', core)
        guide = (S / 'references/v3-model-review.md').read_text(encoding='utf-8')
        for heading in ('## First-reader check', '### Challenge the strongest inference',
                        '### Advisor evidence and sign-off'):
            self.assertIn(heading, guide)
        for name in ('publication-audit', 'research-full'):
            self.assertIn('first-reader check', (ROOT / 'commands' / f'{name}.md').read_text(encoding='utf-8'))
        proof = ROOT / 'evals/first-reader'
        for name in ('cases', 'rubric', 'observed'):
            numbers = re.findall(r'^(\d+)\. ', (proof / f'{name}.md').read_text(encoding='utf-8'), re.M)
            self.assertEqual(numbers, list(map(str, range(1, 9))))
        self.assertTrue((proof / 'proof.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))

    def test_contrast_review_routes_and_complete_trial_artifacts(self):
        # Completeness is mechanical. Grade the actual answers against the separate rubrics.
        core = (S / 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('v3-model-review.md#contrast-check', core)
        guide = (S / 'references/v3-model-review.md').read_text(encoding='utf-8')
        self.assertIn('Center (a), (b) below their respective panels', core)
        for lang, rule in [('en', 'horizontal midpoint'), ('th', 'กึ่งกลางแนวนอน')]:
            self.assertIn(rule, (S / f'references/publication-craft.{lang}.md').read_text(encoding='utf-8'))
        for heading in ('## Contrast check', '## Completion check'):
            self.assertIn(heading, guide)
        for name in ('publication-audit', 'research-full'):
            self.assertIn('contrast and completion', (ROOT / 'commands' / f'{name}.md').read_text(encoding='utf-8'))
        trial = ROOT / 'evals/reader-contrast'
        for suite in ('first-reader', 'reader-contrast'):
            inputs = ROOT / 'evals' / suite
            files = [inputs / 'cases.md', inputs / 'rubric.md']
            files.extend(trial / f'{suite}-{version}.md' for version in ('3.6.0', 'candidate', 'interim', '3.7.0'))
            for path in files:
                with self.subTest(path=path.name):
                    ids = re.findall(r'^(\d+)\. \S', path.read_text(encoding='utf-8'), re.M)
                    self.assertEqual(ids, list(map(str, range(1, 9))))
            self.assertTrue((inputs / 'proof.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
        self.assertTrue((trial / 'centered.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
        self.assertNotEqual((trial / 'proof.png').read_bytes(),
                            (ROOT / 'evals/first-reader/proof.png').read_bytes())

    def test_file_checks_stay_offline(self):
        examples = S / 'examples/v3'
        for name in ('paper.md', 'project.json'):
            with (
                self.subTest(name=name),
                patch('socket.socket.connect', side_effect=AssertionError('unexpected network')) as connect,
                redirect_stdout(StringIO()) as out,
            ):
                self.assertEqual(publication_audit.main([str(examples / name)]), 0)
                connect.assert_not_called()
                self.assertIn('Interpretation requires review', out.getvalue())

    def test_all_24_workflows_are_addressable(self):
        guide = (S / 'references/v3-guide.md').read_text(encoding='utf-8')
        self.assertEqual([int(x) for x in re.findall(r'^\| (\d+) \|', guide, re.M)], list(range(1, 25)))
        for name in ('writing', 'visual', 'story', 'voice', 'quant', 'literature', 'benchmark'):
            self.assertIn(f'v3-{name}.md', guide)

    def test_v5_notices_and_historical_source_retained(self):
        pin = load_json((S / 'provenance/humanizer-v5.json').read_bytes())
        self.assertEqual(pin['tag'], 'v5.0.0')
        self.assertEqual(pin['commit'], 'a7d8ee075f06e624024beac0d4485b179a5e16ab')
        for base in (S, ROOT):
            self.assertEqual(
                hashlib.sha256((base / 'licenses/humanizer-MIT.txt').read_bytes()).hexdigest(),
                pin['license_sha256'],
            )
            notice = (base / 'THIRD_PARTY_NOTICES.md').read_text(encoding='utf-8')
            for term in (pin['commit'], 'v4.0.0', 'v5.0.0'):
                self.assertIn(term, notice)
        self.assertTrue((S / pin['implementation']).is_file())
        self.assertTrue((S / pin['guide']).is_file())
        self.assertTrue((S / 'provenance/humanizer-original.md').is_file())
        self.assertTrue(inspect_style('We utilized this method.'))

    def test_blinded_model_pilot_aggregation_replays_exactly(self):
        def read(name):
            return load_json((ROOT / f'evals/v3-pilot/{name}.json').read_bytes())

        report = benchmark.score(read('blind'), read('assignment'), read('ratings'))
        self.assertEqual(report, read('result'))
        self.assertTrue(report['synthetic'])
        self.assertEqual(report['study'], '7dca2e2542435c870295c742d26c08142581ed113a775f9b1402abe38699e1a3')
        self.assertEqual(report['coverage']['completed'], 36)
        self.assertEqual(report['coverage']['missing_cells'], 0)
