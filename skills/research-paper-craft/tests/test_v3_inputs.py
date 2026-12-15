"""The reader cannot silently turn a missing or partial input into a clean audit."""

from io import BytesIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from rh3.core import Files, load_json
from rh3.documents import extract, read_documents


def archive(**files):
    stream = BytesIO()
    with zipfile.ZipFile(stream, 'w') as z:
        for name, body in files.items():
            z.writestr(name, body)
    return stream.getvalue()


class InputTests(unittest.TestCase):
    def test_office_rejects_excessive_nesting_before_text_extraction(self):
        xml = '<x>' * 513 + '<t>text</t>' + '</x>' * 513
        with self.assertRaisesRegex(ValueError, 'XML structure'):
            extract('example.docx', archive(**{'word/document.xml': xml}))

    def test_bounded_parser_rejects_entity_declarations_and_counts_empty_nodes(self):
        from rh3.xml_reader import parse_xml

        with self.assertRaisesRegex(ValueError, 'declarations'):
            parse_xml('<!DOCTYPE x [<!ENTITY a "a">]><x>&a;</x>')
        with self.assertRaisesRegex(ValueError, 'XML structure'):
            parse_xml('<x><a/><a/></x>', max_elements=2)
        self.assertEqual(parse_xml('<x><a/> a &amp; b</x>', max_elements=2)[0].tail, ' a & b')

    def test_office_lineage_to_csv_and_poster_is_read_only(self):
        from rh3.pipeline import run

        word = archive(
            **{
                '[Content_Types].xml': '<Types><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
                'word/document.xml': '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body><w:p><w:r><w:t>Delay was 10 ms.</w:t></w:r></w:p></w:body></w:document>',
            }
        )
        slides = archive(
            **{
                'ppt/slides/slide3.xml': '<a:p xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:r><a:t>Delay: 25 ms.</a:t></a:r></a:p>'
            }
        )
        values = {
            'a.docx': word,
            'b.pptx': slides,
            'c.tex': b'Delay was 10 ms.',
            'data.csv': b'elapsed\n8\n12\n',
        }
        for name, raw in values.items():
            (self.root / name).write_bytes(raw)
        spec = dict(
            schema_version=1,
            documents=[
                dict(id='word', role='paper', path='a.docx'),
                dict(id='slides', role='slide', path='b.pptx'),
                dict(id='tex', role='abstract', path='c.tex'),
            ],
            quant=dict(checks=[dict(id='avg', op='mean', csv='data.csv', column='elapsed', unit='ms')]),
            consistency=dict(
                metrics=[
                    dict(
                        id='delay',
                        aliases=['Delay'],
                        unit='ms',
                        check='avg',
                        required_in=['word', 'slides', 'tex'],
                    )
                ]
            ),
        )
        result, _ = run(spec, self.files)
        mismatch = [r for r in result['findings'] if r['code'] == 'FACT_SOURCE_CONFLICT']
        self.assertEqual(len(mismatch), 1)
        self.assertIn('slide3.xml', mismatch[0]['location'])
        self.assertFalse(result['modules']['docx']['word']['native_word_verified'])
        self.assertFalse(result['modules']['docx']['word']['rendering_verified'])
        self.assertEqual({name: (self.root / name).read_bytes() for name in values}, values)

    def test_pdf_text_with_optional_dependency_or_explicit_incomplete(self):
        import importlib.util

        if importlib.util.find_spec('pypdf') is None:
            with self.assertRaisesRegex(ValueError, 'pypdf'):
                extract('copy.pdf', b'%PDF-1.4')
            return
        stream = b'BT /F1 12 Tf 10 90 Td (Delay was 25 ms.) Tj ET'
        objects = [
            b'<< /Type /Catalog /Pages 2 0 R >>',
            b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 180 110] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
            b'<< /Length %d >>\nstream\n%s\nendstream' % (len(stream), stream),
        ]
        payload = b'%PDF-1.4\n'
        xref = b'xref\n0 6\n0000000000 65535 f \n'
        for n, data in enumerate(objects, 1):
            xref += b'%010d 00000 n \n' % len(payload)
            payload += b'%d 0 obj\n%s\nendobj\n' % (n, data)
        payload += xref + b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % len(payload)
        text, locators = extract('poster.pdf', payload)
        self.assertEqual(text, 'Delay was 25 ms.')
        self.assertEqual(locators, ['page 1 line 1'])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name)
        self.root = self.parent / 'project'
        self.root.mkdir()
        self.path = self.root / 'trial.csv'
        self.path.write_bytes(b'a,b\nc,d\n')
        self.files = Files(self.root)

    def test_confined_reader_snapshots_each_file(self):
        first = self.files('trial.csv')
        self.path.write_bytes(b'new')
        self.assertEqual(first, self.files('trial.csv'))
        self.assertEqual(list(self.files.hashes), ['trial.csv'])
        self.assertEqual(len(self.files.hashes['trial.csv']), 64)

    def test_rejects_other_roots_streams_and_device_names(self):
        for path in (
            '',
            '.',
            'trial.csv:secret',
            'CON',
            'D:trial.csv',
            'aux.txt',
            '/tmp/a',
            r'\\host\x',
            '../trial.csv',
            r'a\..\trial.csv',
            'a/./file',
            'dir /abc',
            'file.',
            {},
            None,
            'trial.csv\0',
            'bad\npath',
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.files(path)

    def test_symlink_escape(self):
        other = self.parent / 'outside'
        other.write_text('synthetic')
        try:
            (self.root / 'inside').symlink_to(other)
        except OSError:
            self.skipTest('host does not allow unprivileged symlinks')
        with self.assertRaises(ValueError):
            self.files('inside')

    def test_json_strictness(self):
        self.assertEqual(load_json(b'\xef\xbb\xbf{"a":1}'), {'a': 1})
        with self.assertRaisesRegex(ValueError, '64'):
            load_json(b'[' * 65 + b'1' + b']' * 65)
        for bad in (b'[NaN]', b'{"x":1,"x":2}', b'1e900', b'"\xff"', b'"\\ud800"', b'[' * 1200 + b']' * 1200):
            with self.subTest(bad=bad[:15]), self.assertRaises(ValueError):
                load_json(bad)

    def test_inputs_by_id_and_before(self):
        (self.root / 'old.tex').write_bytes(b'A')
        docs = read_documents([dict(id='main', role='paper', path='trial.csv', before='old.tex')], self.files)
        self.assertEqual(docs['main'].text, 'a,b\nc,d\n')
        self.assertEqual(docs['main'].before, 'A')
        self.assertIn('old.tex', self.files.hashes)
        for value in ('trial.csv', dict(), [], [{}], [dict(id='a', role='test', path='trial.csv')] * 2):
            with self.subTest(value=value), self.assertRaises(ValueError):
                read_documents(value, self.files)

    def test_word_runs_deletions_and_caption_table(self):
        doc = archive(
            **{
                'word/document.xml': '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:p><w:r><w:t>First</w:t><w:tab/><w:t>trial</w:t></w:r>'
                '<w:del><w:r><w:t>ignored</w:t></w:r></w:del></w:p>'
                '<w:tbl><w:p><w:r><w:t>Second</w:t></w:r></w:p></w:tbl></w:document>'
            }
        )
        text, loc = extract('x.DOCX', doc)
        self.assertEqual(text, 'First\ttrial\nSecond')
        self.assertEqual(loc, ['paragraph 1', 'paragraph 2'])

    def test_slides_and_notes_by_part_not_invented_page_numbers(self):
        def slide(txt):
            return f'<a:p xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:r><a:t>{txt}</a:t></a:r></a:p>'

        doc = archive(
            **{
                'ppt/slides/slide10.xml': slide('Chart'),
                'ppt/slides/slide2.xml': slide('Name'),
                'ppt/notesSlides/notesSlide7.xml': slide('Caveat'),
            }
        )
        text, loc = extract('talk.pptx', doc)
        self.assertIn('Caveat', text)
        self.assertIn('notesSlide7.xml', loc[text.splitlines().index('Caveat')])
        self.assertIn('slide10.xml', loc[text.splitlines().index('Chart')])

    def test_corrupt_or_unsupported_never_pass(self):
        for path, data in (
            ('a.docx', b''),
            ('a.xlsx', b'x'),
            ('a.md', b''),
            ('a.tex', b'\0'),
            ('a.pptx', archive(other='x')),
            ('a.docx', archive(**{'word/document.xml': '<!DOCTYPE x><x/>'})),
            ('a.docx', archive(**{'word/document.xml': '<x>'.encode('utf-16')})),
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                extract(path, data)

    def test_pdf_dependency_is_optional_not_a_false_pass(self):
        with patch.dict(sys.modules, {'pypdf': None}):
            with self.assertRaisesRegex(ValueError, 'pypdf'):
                extract('a.pdf', b'pdf')
