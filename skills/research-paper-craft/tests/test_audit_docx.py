"""Synthetic OOXML tests only. No native Word rendering is performed."""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/audit_docx.py'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
TYPES = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'

def paragraph(text='Ordinary prose.', props='', runs=None):
    return f'<w:p><w:pPr>{props}</w:pPr>' + (runs if runs is not None else f'<w:r><w:t>{text}</w:t></w:r>') + '</w:p>'

def complex_field(parts, result):
    return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r>' +
            ''.join(f'<w:r><w:instrText>{part}</w:instrText></w:r>' for part in parts) +
            f'<w:r><w:fldChar w:fldCharType="separate"/><w:t>{result}</w:t>'
            '<w:fldChar w:fldCharType="end"/></w:r>')

def numbered_styles():
    return {
        'word/styles.xml': f'''<w:styles xmlns:w="{W}">
          <w:style w:type="paragraph" w:styleId="Plot"><w:pPr><w:numPr><w:numId w:val="2"/></w:numPr></w:pPr></w:style>
          <w:style w:type="paragraph" w:styleId="Grid"><w:pPr><w:numPr><w:numId w:val="9"/></w:numPr></w:pPr></w:style>
        </w:styles>''',
        'word/numbering.xml': f'''<w:numbering xmlns:w="{W}">
          <w:abstractNum w:abstractNumId="4"><w:lvl w:ilvl="0">
            <w:start w:val="1"/><w:numFmt w:val="decimal"/><w:pStyle w:val="Plot"/><w:lvlText w:val="Fig. %1."/>
          </w:lvl></w:abstractNum>
          <w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0">
            <w:start w:val="1"/><w:numFmt w:val="upperRoman"/><w:pStyle w:val="Grid"/><w:lvlText w:val="TABLE %1. "/>
          </w:lvl></w:abstractNum>
          <w:num w:numId="2"><w:abstractNumId w:val="4"/></w:num>
          <w:num w:numId="9"><w:abstractNumId w:val="7"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="4"/></w:lvlOverride></w:num>
        </w:numbering>'''}

class AuditDocxTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.exists(), 'Missing read-only DOCX preflight')
        spec = importlib.util.spec_from_file_location('audit_docx', SCRIPT)
        self.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.mod)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'synthetic.docx'

    def fixture(self, body=None, extras=None):
        with ZipFile(self.path, 'w') as archive:
            archive.writestr('[Content_Types].xml', TYPES)
            archive.writestr('word/document.xml', f'<w:document xmlns:w="{W}" xmlns:m="{M}"><w:body>{body or paragraph()}</w:body></w:document>')
            for name, text in (extras or {}).items():
                archive.writestr(name, text)
        return self.path

    def inspect(self, body=None, extras=None):
        return self.mod.audit_docx(self.fixture(body, extras))

    def codes(self, report):
        return {f['code'] for f in report['findings']}

    def test_no_findings_is_not_native_word_approval(self):
        report = self.inspect()
        self.assertEqual(report['status'], 'manual_review_required')
        for key in ('native_word_verified', 'pagination_verified', 'rendering_verified', 'scientific_semantics_verified'):
            self.assertFalse(report[key])
        self.assertTrue(report['read_only'])

    def test_source_is_byte_identical_after_audit(self):
        self.fixture(paragraph('Many  spaces.'))
        before = self.path.read_bytes()
        self.mod.audit_docx(self.path)
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(len(list(self.path.parent.iterdir())), 1)

    def test_spaces_split_across_runs(self):
        runs = '<w:r><w:t xml:space="preserve">A </w:t></w:r><w:r><w:t xml:space="preserve"> B</w:t></w:r>'
        self.assertIn('REPEATED_SPACES', self.codes(self.inspect(paragraph(runs=runs))))

    def test_justified_soft_break(self):
        body = paragraph(props='<w:jc w:val="both"/>', runs='<w:r><w:t>Text</w:t><w:br/><w:t>Next</w:t></w:r>')
        self.assertIn('JUSTIFIED_SOFT_BREAK', self.codes(self.inspect(body)))

    def test_manual_break_without_explicit_justification_remains_candidate(self):
        self.assertIn('MANUAL_LINE_BREAK', self.codes(self.inspect(paragraph(runs='<w:r><w:br/></w:r>'))))

    def test_distributed_alignment(self):
        self.assertIn('DISTRIBUTED_ALIGNMENT', self.codes(self.inspect(paragraph(props='<w:jc w:val="thaiDistribute"/>'))))

    def test_tracking_and_scaling(self):
        runs = '<w:r><w:rPr><w:spacing w:val="25"/><w:w w:val="85"/></w:rPr><w:t>Text</w:t></w:r>'
        codes = self.codes(self.inspect(paragraph(runs=runs)))
        self.assertTrue({'CHARACTER_SPACING','TEXT_SCALE'}.issubset(codes))

    def test_normal_tracking_and_scaling_not_flagged(self):
        runs = '<w:r><w:rPr><w:spacing w:val="0"/><w:w w:val="100"/></w:rPr><w:t>Text</w:t></w:r>'
        self.assertFalse({'CHARACTER_SPACING','TEXT_SCALE'} & self.codes(self.inspect(paragraph(runs=runs))))

    def test_exact_line_height(self):
        body = paragraph(props='<w:spacing w:line="200" w:lineRule="exact"/>', runs='<m:oMath><m:r><m:t>x</m:t></m:r></m:oMath>')
        self.assertIn('FIXED_LINE_HEIGHT', self.codes(self.inspect(body)))

    def test_style_definition_is_explicitly_not_resolved_style(self):
        styles = f'<w:styles xmlns:w="{W}"><w:style w:styleId="Wide"><w:rPr><w:spacing w:val="40"/></w:rPr></w:style></w:styles>'
        report = self.inspect(extras={'word/styles.xml': styles})
        self.assertIn('CHARACTER_SPACING', self.codes(report))
        self.assertFalse(report['effective_styles_resolved'])
        self.assertIn('word/styles.xml', {f['part'] for f in report['findings']})

    def test_suspicious_glyphs_are_review_candidates_not_replaced(self):
        report = self.inspect(paragraph('¿ □ �'))
        self.assertIn('GLYPH_REVIEW', self.codes(report))
        self.assertTrue(all(f['severity']=='review' for f in report['findings']))

    def test_thai_and_nonbreaking_spaces_not_rewritten(self):
        path = self.fixture(paragraph('ภาษาไทย\u00a010\u202fmm'))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        report = self.mod.audit_docx(path)
        self.assertEqual(digest, report['source_sha256'])
        self.assertNotIn('REPEATED_SPACES', self.codes(report))

    def test_exact_row_height_and_cannot_split(self):
        body = '<w:tbl><w:tr><w:trPr><w:trHeight w:val="180" w:hRule="exact"/><w:cantSplit/></w:trPr><w:tc>' + paragraph() + '</w:tc></w:tr></w:tbl>'
        codes = self.codes(self.inspect(body))
        self.assertTrue({'EXACT_ROW_HEIGHT','UNSPLITTABLE_ROW'}.issubset(codes))

    def test_false_boolean_is_not_enabled(self):
        body = paragraph(props='<w:keepNext w:val="0"/>')
        self.assertNotIn('KEEP_WITH_NEXT', self.codes(self.inspect(body)))

    def test_blank_paragraph_chain_but_not_one_required_paragraph(self):
        self.assertNotIn('BLANK_PARAGRAPH_CHAIN', self.codes(self.inspect('<w:p/>'+paragraph())))
        self.assertIn('BLANK_PARAGRAPH_CHAIN', self.codes(self.inspect('<w:p/><w:p/>'+paragraph())))

    def test_stale_field_error(self):
        self.assertIn('FIELD_ERROR_TEXT', self.codes(self.inspect(paragraph('Error! Reference source not found.'))))

    def test_typed_references_cannot_borrow_a_number_from_another_kind(self):
        body = (paragraph('See Fig. 2 and Table 2.') + paragraph('Fig. 1. PRIVATE_LABEL') +
                paragraph('Table 2: Results'))
        report = self.inspect(body)
        rows = {f['code']: f for f in report['findings']}
        self.assertEqual(set(rows), {'CALLOUT_WITHOUT_CAPTION', 'CAPTION_WITHOUT_CALLOUT'})
        self.assertEqual(rows['CALLOUT_WITHOUT_CAPTION']['location'], 'paragraph[1]')
        self.assertEqual(rows['CALLOUT_WITHOUT_CAPTION']['values'], {'kind': 'figure', 'number': '2'})
        self.assertEqual(rows['CAPTION_WITHOUT_CALLOUT']['location'], 'paragraph[2]')
        self.assertNotIn('PRIVATE_LABEL', json.dumps(report))

    def test_duplicate_caption_is_located_even_when_referenced(self):
        report = self.inspect(paragraph('Figure 2 shows both cases.') + paragraph('Fig. 2. One') +
                              paragraph('Figure 2: Two'))
        self.assertEqual(self.codes(report), {'DUPLICATE_CAPTION'})
        self.assertEqual(report['findings'][0]['location'], 'paragraph[3]')

    def test_thai_digits_split_runs_and_nonbreaking_space(self):
        body = (paragraph('ดังแสดงในรูปที่ ๑ และตารางที่ 2') +
                paragraph(runs='<w:r><w:t>ภาพ</w:t></w:r><w:r><w:t>ที่\u00a01 รายการ</w:t></w:r>',
                          props='<w:pStyle w:val="Caption"/>') + paragraph('ตารางที่ ๒: ผลการทดสอบ'))
        report = self.inspect(body)
        self.assertEqual(self.codes(report), set())
        self.assertEqual([(c['kind'],c['number']) for c in report['cross_references']['captions']],
                         [('figure','1'),('table','2')])

    def test_body_sentences_are_not_captions(self):
        report = self.inspect(paragraph('รูปที่ ๑ แสดงผลตามกลุ่ม') + paragraph('รูปที่ 1: จำนวนรายการ') +
                              paragraph('Table II shows the observations.') + paragraph('TABLE II'))
        self.assertEqual(self.codes(report), set())
        self.assertEqual([c['paragraph'] for c in report['cross_references']['captions']], [2,4])

    def test_references_in_ranges_lists_and_supplementary_panels(self):
        body = (paragraph('Compare Figs. 1–3, 5 and 7. See Fig. S1(a) and Tables I and II.') +
                ''.join(paragraph(f'Fig. {n}. Caption') for n in ['1','2','3','5','7','S1']) +
                paragraph('Table I: first') + paragraph('Table II: second'))
        report = self.inspect(body)
        self.assertEqual(self.codes(report), set())
        self.assertEqual(len(report['cross_references']['callouts']), 8)

    def test_large_or_reversed_range_is_not_expanded(self):
        for interval in ('1–9999','7–2'):
            report = self.inspect(paragraph(f'See Figs. {interval}.'))
            self.assertIn('REFERENCE_RANGE_REVIEW', self.codes(report))
            self.assertLessEqual(len(report['cross_references']['callouts']), 2)

    def test_chapter_numbers_are_not_truncated_to_incorrect_targets(self):
        report = self.inspect(paragraph('See Fig. 2.3, Fig. 3-4 and figure 123456.'))
        self.assertEqual(report['cross_references']['callouts'], [])
        report = self.inspect(paragraph('See Figure 2.') + paragraph('Figure 2-3. Overview', '<w:pStyle w:val="Caption"/>'))
        self.assertIn('CALLOUT_WITHOUT_CAPTION', self.codes(report))
        self.assertEqual(report['cross_references']['captions'], [])

    def test_prose_after_a_list_is_not_a_reference(self):
        for text in ('As shown in Figs. 1 and 2, 54% passed.', 'ดังรูปที่ ๑ และ ๒, ๓๐ ตัวอย่างผ่าน',
                     'In Figures 1, 2, 35% passed.', 'See Figures 1, and 2.'):
            with self.subTest(text=text):
                report = self.inspect(paragraph(text) + paragraph('Figure 1: Left') + paragraph('Figure 2: Right'))
                self.assertEqual(self.codes(report), set())
                self.assertEqual(len(report['cross_references']['callouts']), 2)

    def test_thai_compounds_do_not_introduce_figure_references(self):
        body = paragraph('คุณภาพ 3 ระดับ ประสิทธิภาพ 2 เท่า สถานภาพ 3 กลุ่ม และปัญหาสุขภาพ 2 ครั้ง')
        report = self.inspect(body + paragraph('ดูภาพที่ 1') + paragraph('ภาพ ๑: ตัวอย่าง'))
        self.assertEqual(self.codes(report), set())
        self.assertEqual(len(report['cross_references']['callouts']), 1)

    def test_en_dash_after_a_singular_label_does_not_drop_the_last_numbers(self):
        body = paragraph('See Fig. 2–4.') + ''.join(paragraph(f'Fig. {n}. Plot') for n in (2,3,4))
        report = self.inspect(body)
        self.assertEqual(self.codes(report), set())
        self.assertEqual([r['number'] for r in report['cross_references']['callouts']], ['2','3','4'])

    def test_sequence_repeat_and_unrelated_sequences_do_not_introduce_captions(self):
        for field in (r' SEQ Figure \c ', r' SEQ Example '):
            body = (paragraph('Figure 1. Example') +
                    paragraph(runs='<w:r><w:t>Figure </w:t></w:r>' + complex_field([field], '1') +
                              '<w:r><w:t> shows results.</w:t></w:r>'))
            report = self.inspect(body)
            self.assertEqual(self.codes(report), set())
            self.assertEqual(len(report['cross_references']['captions']), 1)

    def test_uncached_sequence_requires_review_without_inventing_a_number(self):
        body = paragraph(runs='<w:r><w:t>Figure </w:t></w:r>' + complex_field([' SEQ Figure '], '') +
                         '<w:r><w:t> Diagram</w:t></w:r>')
        report = self.inspect(body)
        self.assertEqual(self.codes(report), {'CAPTION_NUMBER_REVIEW', 'REPEATED_SPACES'})
        self.assertEqual(report['cross_references']['captions'], [])

    def test_self_mention_in_caption_is_not_a_body_reference(self):
        report = self.inspect(paragraph('Fig. 4. This is Fig. 4 in the appendix.'))
        self.assertEqual(self.codes(report), {'CAPTION_WITHOUT_CALLOUT'})

    def test_repeated_valid_callouts_do_not_duplicate_warnings(self):
        report = self.inspect(paragraph('See Fig. 3.') + paragraph('Refer to Fig. 3.'))
        self.assertEqual([r['code'] for r in report['findings']], ['CALLOUT_WITHOUT_CAPTION'])
        self.assertEqual(len(report['cross_references']['callouts']), 2)

    def test_thai_bookmark_with_combining_marks_stays_private(self):
        ref = paragraph(runs=complex_field([' REF รูปที่สาม '], '3'))
        report = self.inspect(ref)
        self.assertEqual(self.codes(report), {'MISSING_BOOKMARK'})
        self.assertNotIn('รูปที่สาม', json.dumps(report, ensure_ascii=False))
        target = paragraph(runs='<w:bookmarkStart w:id="6" w:name="รูปที่สาม"/><w:r><w:t>3</w:t></w:r>'
                           '<w:bookmarkEnd w:id="6"/>')
        self.assertEqual(self.codes(self.inspect(target + ref)), set())

    def test_stale_cached_label_with_a_valid_but_different_bookmark(self):
        target = paragraph(runs='<w:bookmarkStart w:id="6" w:name="_Named"/><w:r><w:t>Figure 2: Item</w:t></w:r>'
                           '<w:bookmarkEnd w:id="6"/>')
        for field in (complex_field([' REF ', '_Named '], 'Fig. 1'),
                      '<w:fldSimple w:instr=" REF _Named "><w:r><w:t>Fig. 1</w:t></w:r></w:fldSimple>'):
            body = paragraph('See Fig. 2.') + paragraph('Figure 1: Other') + target
            report = self.inspect(body + paragraph(runs='<w:r><w:t>See </w:t></w:r>'+field))
            self.assertEqual(self.codes(report), {'CACHED_REFERENCE_MISMATCH'})
            self.assertEqual(report['findings'][0]['location'], 'paragraph[4]')
            self.assertNotIn('_Named', json.dumps(report))
        for instruction, cached in [(' REF _Named ', 'Figure 2'), (' PAGEREF _Named ', '7'), (' REF _Named ', '2')]:
            report = self.inspect(target + paragraph('Compare Fig. 2.') +
                                  paragraph(runs=complex_field([instruction], cached)))
            self.assertNotIn('CACHED_REFERENCE_MISMATCH', self.codes(report))

    def test_reference_scan_limit_never_certifies_an_incomplete_set(self):
        self.mod.MAX_REFERENCES = 3
        report = self.inspect(paragraph('See Figs. 1–15.') + paragraph('Figure 1: Item'))
        self.assertTrue(report['cross_references']['truncated'])
        self.assertEqual(self.codes(report), {'REFERENCE_SCAN_LIMIT'})
        self.assertLessEqual(len(report['cross_references']['callouts']), 3)

    def test_reference_focus_does_not_silently_claim_a_full_pass(self):
        args = [sys.executable, '-B', str(SCRIPT), str(self.path), '--references-only', '--fail-on-findings']
        self.fixture(paragraph('Two  spaces.'))
        run = subprocess.run(args+['--json'], capture_output=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report['status'], 'manual_review_required')
        self.assertEqual(report['findings_scope'], 'cross_references')
        self.assertEqual(report['other_findings_count'], 1)
        self.assertEqual(report['findings'], [])
        self.fixture(paragraph('See Fig. 7.') + paragraph('Error! Bookmark not defined.'))
        run = subprocess.run(args, capture_output=True)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn(b'figure 7', run.stdout)
        self.assertIn(b'FIELD_ERROR_TEXT', run.stdout)

    def test_word_numbering_is_inferred_from_styles_not_caption_text(self):
        body = (paragraph('Fig. 1 shows the sample. See Fig. 2 and Table IV.') +
                paragraph('Sampling', '<w:pStyle w:val="Plot"/>') +
                paragraph('See also Table IV.', '<w:pStyle w:val="Plot"/>') +
                paragraph('Summary', '<w:pStyle w:val="Grid"/>'))
        report = self.inspect(body, numbered_styles())
        self.assertEqual(self.codes(report), set())
        captions = report['cross_references']['captions']
        self.assertEqual([r['number'] for r in captions], ['1', '2', 'IV'])
        self.assertTrue(all(r['source'] == 'numbering' for r in captions))
        self.assertEqual(len(report['cross_references']['callouts']),4)
        self.assertFalse(report['rendering_verified'])

    def test_direct_numbering_and_explicit_style_cancellation(self):
        props = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>'
        cancel = '<w:pStyle w:val="Plot"/><w:numPr><w:numId w:val="0"/></w:numPr>'
        body = paragraph('Fig. 1 illustrates this.') + paragraph('Aside', cancel) + paragraph('Plot', props)
        report = self.inspect(body, numbered_styles())
        self.assertEqual([r['paragraph'] for r in report['cross_references']['captions']], [3])
        self.assertEqual(self.codes(report), set())

    def test_word_sequence_fields_in_simple_and_split_complex_form(self):
        body = (paragraph('See Figures 2 and 3.') +
                paragraph(runs='<w:r><w:t>Figure </w:t></w:r>' + complex_field([' SE','Q Figure '], '2') +
                          '<w:r><w:t> Distribution</w:t></w:r>') +
                paragraph(runs='<w:r><w:t>Figure </w:t></w:r><w:fldSimple w:instr=" SEQ Figure ">'
                          '<w:r><w:t>3</w:t></w:r></w:fldSimple><w:r><w:t> Timeline</w:t></w:r>'))
        report = self.inspect(body)
        self.assertEqual(self.codes(report), set())
        self.assertEqual([r['source'] for r in report['cross_references']['captions']], ['field', 'field'])

    def test_missing_bookmarks_despite_visible_results_do_not_expose_names(self):
        simple = '<w:fldSimple w:instr=" REF _PrivateKey "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
        report = self.inspect(paragraph(runs=simple) + paragraph(runs=complex_field(
            [' PAGE','REF "_PrivatePage" ', r'\h '], '3')))
        self.assertEqual([r['code'] for r in report['findings']], ['MISSING_BOOKMARK']*2)
        self.assertEqual(report['cross_references']['bookmark_fields'], 2)
        self.assertNotIn('_Private', json.dumps(report))

    def test_forward_target_and_unrelated_fields_are_not_broken(self):
        body = (paragraph(runs=complex_field([' REF ', '_Later ', r'\h '], '1') +
                          complex_field([' PAGE '], '2')) +
                paragraph(runs='<w:bookmarkStart w:id="3" w:name="_Later"/><w:r><w:t>ok</w:t></w:r>'
                          '<w:bookmarkEnd w:id="3"/>'))
        report = self.inspect(body)
        self.assertEqual(self.codes(report), set())
        self.assertEqual(report['cross_references']['bookmark_fields'], 1)

    def test_deleted_moved_hidden_header_and_table_of_figures_text_do_not_count(self):
        body = (paragraph('See Fig. 1.') + paragraph('Figure 1: Actual') +
                paragraph('Figure 1: Actual', '<w:pStyle w:val="TableofFigures"/>') +
                '<w:moveFrom>' + paragraph('See Fig. 2.') + '</w:moveFrom>' +
                paragraph(runs='<w:del><w:r><w:t>See Fig. 3.</w:t></w:r></w:del>' +
                          '<w:r><w:rPr><w:vanish/></w:rPr><w:t>See Fig. 4.</w:t></w:r>'))
        report = self.inspect(body, {'word/header1.xml':f'<w:hdr xmlns:w="{W}">{paragraph("Fig. 6.")}</w:hdr>'})
        self.assertEqual(self.codes(report), set())
        self.assertEqual(len(report['cross_references']['callouts']), 1)
        self.assertEqual(len(report['cross_references']['captions']), 1)

    def test_equations_counted_not_certified(self):
        body = paragraph(runs='<m:oMath><m:r><m:t>x</m:t></m:r></m:oMath>')
        report = self.inspect(body)
        self.assertEqual(report['inventory']['equations'], 1)
        self.assertFalse(report['scientific_semantics_verified'])

    def test_headers_and_footers_are_scanned(self):
        hdr = f'<w:hdr xmlns:w="{W}">{paragraph("Header  text")}</w:hdr>'
        report = self.inspect(extras={'word/header1.xml':hdr})
        self.assertIn('word/header1.xml', {f['part'] for f in report['findings']})

    def test_part_hashes_available_for_comparison(self):
        report = self.inspect()
        self.assertIn('word/document.xml', report['part_sha256'])

    def test_wrong_file_type_rejected(self):
        path = Path(self.temp.name)/'paper.pdf'
        path.write_bytes(b'%PDF')
        with self.assertRaises(ValueError):
            self.mod.audit_docx(path)

    def test_bad_zip_rejected(self):
        self.path.write_bytes(b'not a zip')
        with self.assertRaises(ValueError):
            self.mod.audit_docx(self.path)

    def test_missing_document_rejected(self):
        with ZipFile(self.path,'w') as archive:
            archive.writestr('[Content_Types].xml', TYPES)
        with self.assertRaises(ValueError):
            self.mod.audit_docx(self.path)

    def test_malformed_xml_not_silently_skipped(self):
        self.fixture(extras={'word/styles.xml':'<broken>'})
        with self.assertRaises(ValueError):
            self.mod.audit_docx(self.path)

    def test_doctype_rejected(self):
        self.fixture(extras={'word/styles.xml':'<!DOCTYPE x [<!ENTITY a "x">]><x>&a;</x>'})
        with self.assertRaises(ValueError):
            self.mod.audit_docx(self.path)

    def test_unsupported_namespace_not_clean_report(self):
        with ZipFile(self.path, 'w') as archive:
            archive.writestr('[Content_Types].xml', TYPES)
            archive.writestr('word/document.xml', '<document/>')
        with self.assertRaises(ValueError):
            self.mod.audit_docx(self.path)

    def test_no_manuscript_excerpts_leak_into_report(self):
        report = self.inspect(paragraph('PRIVATE_STUDY_NAME  confidential'))
        self.assertNotIn('PRIVATE_STUDY_NAME', json.dumps(report))

    def test_cli_json_and_findings_exit(self):
        self.fixture(paragraph('Two  spaces.'))
        run = subprocess.run([sys.executable,'-B',str(SCRIPT),str(self.path),'--json','--fail-on-findings'],capture_output=True,text=True)
        self.assertEqual(run.returncode,1,run.stderr)
        self.assertEqual(json.loads(run.stdout)['status'],'manual_review_required')

if __name__ == '__main__':
    unittest.main()
