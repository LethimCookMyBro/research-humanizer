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
            self.assertIn(f'](references/publication-craft.{lang}.md)',(S/'SKILL.md').read_text(encoding='utf-8'))
            for topic in ('paper','writing','methods','visuals','submission','full-paper','ars-integration'):
                self.assertIn(f'publication-craft.{lang}.md',(S/f'references/{topic}.{lang}.md').read_text())
        self.assertIn('publication-craft',(S/'assets/ars-handoff.md').read_text())
    def test_story_and_integrity(self):
        for term in ('reader','internal RQ identifiers','venue requires','material limitations','unused','required disclosure','negative findings'):
            self.assertIn(term,self.guide())
    def test_development_uses_synthetic_material(self):
        core=(S/'SKILL.md').read_text()
        self.assertIn('only designated private inputs',core)
        self.assertIn('synthetic fixtures',core)
        self.assertIn('synthetic fixtures',(ROOT/'CONTRIBUTING.md').read_text())
    def test_checkers_are_routed_in_both_languages(self):
        for language in ('en','th'):
            for token in ('RQ_LABEL_REVIEW','ATTACHMENT_REVIEW','--references-only'):
                self.assertIn(token,self.guide(language))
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
    def test_narrative_boundary_check(self):
        for term in ('paragraph and section boundary','last sentence','first sentence','smallest supported bridge','Reorder paragraphs'):
            self.assertIn(term,self.guide())
    def test_continuity_survives_compression(self):
        for term in ('reverse outline','incoming premise','outgoing implication','reader order','after compression','intermediate reasoning'):
            self.assertIn(term,self.guide())
    def test_earned_payoff_not_hype(self):
        for term in ('earned payoff','negative result','Do not manufacture a wow moment','withhold the main result','conclusion returns to the opening question','Do not introduce new findings'):
            self.assertIn(term,self.guide())
    def test_narrative_scope_and_thai(self):
        for term in ('flexible argument','local language edit','incomplete study','Abstracts'):
            self.assertIn(term,self.guide())
        for term in ('ประโยคท้าย','ประโยคแรก','สะพานเชื่อม','เหตุผลขั้นกลาง','ไม่บังคับสร้างจังหวะว้าว','ตอนจบย้อนตอบคำถาม'):
            self.assertIn(term,self.guide('th'))
    def test_new_narrative_scenarios(self):
        t=(ROOT/'evals/publication-craft-scenarios.md').read_text(encoding='utf-8')
        for case in ('P13','P14','P15','P16','P17'):
            self.assertIn(case,t)
if __name__=='__main__': unittest.main()
