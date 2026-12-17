import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.humanize import edit, inspect_style


class HumanizerTests(unittest.TestCase):
    def test_academic_checks_give_line_specific_advice_not_automatic_edits(self):
        for code, sentence in (
            ('PROOF', 'Our results prove that the system works.'),
            ('PROOF', 'ผลการทดลองพิสูจน์ว่าระบบนี้ได้ผล'),
            ('MAGNITUDE', 'Our method substantially outperforms the baseline.'),
            ('NOVELTY', 'This is the first-ever study of virtual maps.'),
            ('CITATIONS', 'Similar work [1][2][3][4].'),
        ):
            with self.subTest(code=code, sentence=sentence):
                text = 'We recorded each attempt.\n' + sentence
                result = edit(text, 'review')
                self.assertIn('prose:line 2: ACADEMIC_' + code, result['output'])
                self.assertEqual(edit(text)['output'], text)
                self.assertFalse(result['changed_lines'])

    def test_no_academic_warning_for_defensible_phrasing(self):
        for text in (
            'We prove the following theorem by induction.',
            'These results suggest a possible effect.',
            'Our method substantially outperforms the baseline by 3 points.',
            'We do not claim that the results prove the hypothesis.',
            'Aim 1: We will develop a model to test whether noise predicts delay.',
            'The sample was collected in May.',
            'The vector is $v = [1,2,3,4]$.',
            'ผลการทดลองบ่งชี้ว่าความล่าช้าอาจลดลง',
            '> Our results prove this.',
            '## References\nOur results prove this.',
            '```\nOur results prove this.\n```',
        ):
            with self.subTest(text=text):
                self.assertNotIn('ACADEMIC_', edit(text, 'review', genre='proposal')['output'])

    def test_proxy_is_not_an_outcome(self):
        for before, after in (
            ('Users opened the video.', 'Users preferred the video.'),
            ('ผู้เข้าร่วมเปิดวิดีโอ', 'ผู้เข้าร่วมชอบวิดีโอ'),
        ):
            self.assertIn('INFERENCE_CHANGED', edit(before, 'review', candidate=after)['output'])
            self.assertNotIn('INFERENCE_CHANGED', edit(before, 'review', candidate=before)['output'])

    def test_proposal_review_thai_and_candidate_boundaries(self):
        text = 'วัตถุประสงค์ที่ 1 เพื่อพัฒนาเครื่องมือ\nหากวัตถุประสงค์ที่ 1 สำเร็จ เราจะสร้างผลกระทบในวงกว้าง'
        report = edit('Draft', 'review', candidate=text, genre='proposal')['output']
        for code in ('AIM', 'DEPENDENCY', 'FEASIBILITY'):
            self.assertIn('ACADEMIC_' + code, report)
            self.assertNotIn('ACADEMIC_' + code, edit(text, 'review')['output'])
        self.assertIn('ACADEMIC_FEASIBILITY', edit(text, 'edits', genre='proposal')['output'])
        self.assertEqual(text, edit(text, genre='proposal')['output'])
        with self.assertRaises(ValueError):
            edit(text, genre='unknown')

    def test_local_evidence_must_belong_to_the_comparison(self):
        for line in (
            'Method B substantially outperforms A [17].',
            'Our method substantially outperforms the baseline. The test took 3 seconds.',
            'ระบบของเราดีกว่าวิธีเดิมอย่างมาก',
        ):
            self.assertIn('ACADEMIC_MAGNITUDE', edit(line, 'review')['output'])
        self.assertNotIn('ACADEMIC_', edit('The claim was “our results prove it”.', 'review')['output'])

    def test_quoted_html_and_subsequent_prose(self):
        literal = 'The tag is `<blockquote>`.\n'
        self.assertIn('ACADEMIC_PROOF', edit(literal + 'The data prove X.', 'review')['output'])
        self.assertEqual(edit(literal + 'We utilized a scale.')['output'], literal + 'We used a scale.')
        self.assertNotIn('ACADEMIC_', edit('Use `the data prove x` as a test.', 'review')['output'])
        quoted = (
            '<BLOCKQUOTE cite="src">\n<blockquote>Nested</blockquote>\nWe utilized a scale.\n</BLOCKQUOTE>'
        )
        self.assertEqual(edit(quoted + '\nWe utilized a scale.')['output'], quoted + '\nWe used a scale.')
        self.assertEqual(edit('<blockquote>\nWe utilized a scale.')['changed_lines'], [])

    def test_structural_protection_and_local_copyedits(self):
        for chunk in (
            r'\begin{verbatim}' + '\nWe utilized a pool.\n' + r'\end{verbatim}',
            'References\n=========\nWe utilized a pool.',
            "'A line\nWe utilized a pool.\nEnd.'",
            '“A line\nWe utilized a pool.\nEnd.”',
            '`A multiline\nWe utilized a pool.\ncode span`',
            '    We utilized a pool.',
            '\\[\nWe utilized a pool.\n\\]',
            '---\nname: Example\n---\n> We utilized a pool.',
        ):
            with self.subTest(chunk=chunk):
                self.assertEqual(edit(chunk)['output'], chunk)
        for lead in ("The scale’s needle moved.", 'She wrote “go”.', 'The score was $x$.'):
            with self.subTest(lead=lead):
                self.assertEqual(edit(lead + '\nWe utilized a pool.')['output'], lead + '\nWe used a pool.')

    def test_command_title_and_data_are_not_copyediting_targets(self):
        for chunk in (
            'We utilized a pool.\n===================',
            'git commit -m "We utilized a scale."',
            '| We utilized a pool. |',
            'name: We utilized a pool.',
        ):
            self.assertEqual(edit(chunk)['output'], chunk)

    def test_26_upstream_areas_have_executable_examples(self):
        cases = [
            'Not just speed, but precision.',
            'Let that sink in.',
            'At its core, it turns.',
            'Let’s dive in.',
            'Some might say the test is over.',
            'This is smooth, fast, and reliable.',
            'We measured. We checked. We waited.',
            'A — B — C.',
            'It might arguably matter.',
            'A data-driven user-centric real-time tool.',
            'The rate was calculated.',
            'We delve into the intricate landscape.',
            'A monumental shift.',
            'It is deeply connected to work.',
            'The method ran, highlighting the need.',
            'A groundbreaking tool.',
            'Experts say it works.',
            'It serves as a control.',
            '**Speed** is **important**.',
            '# 🚀 Overview',
            '“Quoted.”',
            'I hope this helps.',
            'My training data ends in June.',
            '# Results\nResults are important.',
            'The table below compares them.',
            'As you already know, heat dissipates.',
        ]
        for number, text in enumerate(cases, 1):
            with self.subTest(number=number):
                findings = inspect_style(text)
                self.assertIn(f'VOICE_V5_{number:02}', {f['code'] for f in findings})

    def test_default_one_revision_edits_once_and_review_has_no_rewrite(self):
        draft = 'We utilized a scale in order to count items.\n'
        clean = 'We used a scale to count items.\n'
        self.assertEqual(edit(draft)['output'], clean)
        edits = edit(draft, 'edits')['output']
        self.assertEqual(edits.count(clean), 1)
        self.assertIn('line 1', edits)
        review = edit(draft, 'review')['output']
        self.assertNotIn(clean, review)
        self.assertIn('line 1', review)
        self.assertEqual(edit(clean)['output'], clean)

    def test_preserve_strong_prose_and_meaning(self):
        for source in (
            'The motor stopped.',
            'Demand may have risen by 6% [1].',
            'The delay was 20 ms.\r\n',
            'The method was associated with noise.',
            'Authors call this “in order to”.',
            'We utilized data [1].',
            'We utilized 18 samples.',
            'The difference was not significant.',
        ):
            self.assertEqual(edit(source)['output'], source)

    def test_preserve_metadata_code_quotations_links_and_references(self):
        for protected in (
            '---\ntitle: We utilized an index\n---\n',
            '~~~\nWe utilized a list\n~~~\n',
            '```python\nWe utilized a list\n```\n',
            'Use `in order to` here.',
            'We utilized [data](https://example.org).',
            'We read the phrase "in order to".',
            '# We utilized a sample',
            '> We utilized a term',
            '### References\nWe utilized a book.',
            '“We read this verse\nWe utilized a term\nin a title.”',
            'We utilized $z$.',
        ):
            with self.subTest(protected=protected):
                self.assertEqual(edit(protected)['output'], protected)

    def test_thai_and_locked_phrases(self):
        self.assertEqual(edit('เราทำการบันทึกเวลา')['output'], 'เราบันทึกเวลา')
        self.assertEqual(
            edit('We utilized an index.', locked_terms=['utilized'])['output'], 'We utilized an index.'
        )

    def test_candidate_only_review_reports_semantic_drift(self):
        result = edit('The rate rose by 3%.', 'review', candidate='The rate fell by 3%.')
        self.assertIn('DIRECTION_CHANGED', result['output'])
        with self.assertRaises(ValueError):
            edit('The rate rose by 3%.', candidate='The rate rose by 7%.')

    def test_incomplete_regions_and_unknown_mode(self):
        with self.assertRaises(ValueError):
            edit('Use me.', 'verbose')
        self.assertEqual(edit('```\nWe utilized an index.')['output'], '```\nWe utilized an index.')
