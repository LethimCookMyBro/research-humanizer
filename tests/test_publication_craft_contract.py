"""Cross-disciplinary publication craft contracts; not model or scientific evaluation."""
from pathlib import Path
import re
import unittest
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'skills/research-paper-craft'
class PublicationCraftContracts(unittest.TestCase):
    def guide(self,lang='en'):
        return (S/f'references/publication-craft.{lang}.md').read_text(encoding='utf-8')
    def test_bilingual_rule_ids(self):
        for lang in ('en','th'):
            self.assertEqual(re.findall(r'^## (R\d+)\b',self.guide(lang),re.M),['R57','R58','R59','R60','R61'])
    def test_routes(self):
        for lang in ('en','th'):
            for topic in ('paper','writing','methods','visuals','submission','full-paper','ars-integration'):
                self.assertIn(f'publication-craft.{lang}.md',(S/f'references/{topic}.{lang}.md').read_text())
        self.assertIn('publication-craft',(S/'assets/ars-handoff.md').read_text())
    def test_story_and_integrity(self):
        for term in ('reader','internal RQ identifiers','venue requires','material limitations','unused','required disclosure','negative findings'):
            self.assertIn(term,self.guide())
    def test_field_terms(self):
        for term in ('established terminology','author-defined','first substantive use','Introduction','abbreviations','source'):
            self.assertIn(term,self.guide())
    def test_math_dependency(self):
        for term in ('symbol','indices','units','where','implementation','unused equation','proof','actual use'):
            self.assertIn(term,self.guide())
    def test_visual_semantics(self):
        for term in ('shared visual encoding','same color','grayscale','panel','caption','cross-reference','top of a page','venue','table'):
            self.assertIn(term,self.guide())
    def test_photo_vs_product(self):
        for term in ('ask the researcher','actual experiment','manufacturer','reuse rights','background removal','not study evidence','original','consent'):
            self.assertIn(term,self.guide())
    def test_global_scope(self):
        for term in ('qualitative','theoretical','clinical','cybersecurity','not mandatory','language-only'):
            self.assertIn(term,self.guide())
    def test_thai_scope(self):
        for term in ('นิยามขึ้นเอง','ครั้งแรก','ตัวแปร','เลขรูป','สี','ขอรูปจริง','ข้อจำกัด','ไม่บังคับ'):
            self.assertIn(term,self.guide('th'))
    def test_examples_not_evaluation(self):
        t=(ROOT/'evals/publication-craft-scenarios.md').read_text(encoding='utf-8')
        for term in ('Not Run','synthetic','qualitative','theoretical','clinical','cybersecurity'):
            self.assertIn(term,t)
if __name__=='__main__': unittest.main()
