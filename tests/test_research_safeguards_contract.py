"""Static safeguard coverage and authored scenario checks, not model evaluation."""
import hashlib
import json
from pathlib import Path
import re
import unittest
R=Path(__file__).resolve().parents[1]; S=R/'skills/research-paper-craft'
class SafeguardContracts(unittest.TestCase):
    def guide(self,lang='en'):
        p=S/f'references/research-safeguards.{lang}.md'
        self.assertTrue(p.exists(),'Task-loaded safeguards module missing')
        return p.read_text(encoding='utf-8')
    def test_bilingual_route(self):
        t=(S/'SKILL.md').read_text()
        for lang in ('en','th'): self.assertIn(f'research-safeguards.{lang}.md',t)
    def test_bilingual_rule_identity(self):
        for lang in ('en','th'):
            self.assertEqual(re.findall(r'^## (R\d+)\b',self.guide(lang),re.M),['R51','R52','R53','R54','R55','R56'])
    def test_reading_marks_is_not_arbitrary_deletion(self):
        t=self.guide()
        for k in ('commented version','heading is not permission to delete','author-confirmed','assistant inference','replacement','duplicate photographs'):
            self.assertIn(k,t)
    def test_write_upload_publish_are_separate(self):
        t=self.guide()
        for k in ('edit','upload','submit','publication','authorization','concurrent','read-back'):
            self.assertIn(k,t)
    def test_sample_and_evidence_states(self):
        t=self.guide()
        for k in ('recruited','analyzed','independent unit','development','pilot','actual sessions','deployed','experienced'):
            self.assertIn(k,t)
    def test_event_and_clock_semantics(self):
        t=self.guide()
        for k in ('visible feedback','clock','timestamp ties','automatic','first-opening latency','equal time bins','join cardinality','precision'):
            self.assertIn(k,t)
    def test_aggregation_is_not_opportunity_zero(self):
        t=self.guide()
        for k in ('mean of individual ratios','pooled ratio','no opportunity','missing','zero','percentage points','unrounded','sensitivity'):
            self.assertIn(k,t)
    def test_measurement_interpretation(self):
        t=self.guide()
        for k in ('displayed','read','scale anchors','randomized','culture','designed difficulty','measured difficulty','interaction','exploratory'):
            self.assertIn(k,t)
    def test_graph_and_reference_dependencies(self):
        t=self.guide()
        for k in ('caption','legend','panel','DOI','cross-artifact','independent verification','component render','backend','exported'):
            self.assertIn(k,t)
    def test_ethics_and_data_minimization(self):
        t=self.guide().lower()
        for k in ('exemption','approval','consent','funding','re-identification','least','hidden sheets','recipient'):
            self.assertIn(k,t)
    def test_scope_not_universal_venue_policy(self):
        t=self.guide()
        for k in ('not universal','qualitative','theoretical','only relevant','Language-only','no fixed','not a direct transcript'):
            self.assertIn(k,t)
    def test_existing_records_are_reused(self):
        t=self.guide()
        for k in ('Decision log','Number ledger','Source manifest','QA report','paper-map.csv','metric-plan.csv','no parallel ledger'):
            self.assertIn(k,t)
    def test_full_paper_and_ars_handoff(self):
        for lang in ('en','th'):
            for name in ('full-paper','ars-integration','evidence','evaluation','visuals','submission','records'):
                self.assertIn(f'research-safeguards.{lang}.md',(S/f'references/{name}.{lang}.md').read_text())
        self.assertIn('Research safeguards',(S/'assets/ars-handoff.md').read_text())
    def mapping(self):
        p=S/'provenance/safeguards-map.v2.3.4.json'; self.assertTrue(p.exists())
        return json.loads(p.read_text())
    def test_all_72_source_items_mapped(self):
        d=self.mapping(); self.assertEqual([x['source_item'] for x in d['items']],list(range(1,73)))
        for x in d['items']:
            self.assertTrue(x['scope']); self.assertTrue(x['adaptation']);self.assertTrue(x['existing_rules'])
            for lang in ('en','th'):
                self.assertTrue((S/x['targets'][lang]).exists())
    def test_source_provenance_and_limits(self):
        d=self.mapping(); self.assertEqual(d['source_kind'],'user-supplied synthesis')
        self.assertFalse(d['private_linked_sources_inspected']);self.assertFalse(d['universal_validation_claimed'])
        self.assertRegex(d['source_sha256'],r'^[0-9a-f]{64}$')
    def test_no_private_paths_or_project_constants_copied(self):
        text=self.guide()+self.guide('th')+json.dumps(self.mapping())
        self.assertNotIn('/Users/',text)
        self.assertNotIn('C:\\Users\\',text)
        self.assertFalse(self.mapping()['raw_private_source_redistributed'])
    def cases(self):
        p=R/'evals/research-safeguards-cases.jsonl';self.assertTrue(p.exists())
        return [json.loads(x) for x in p.read_text().splitlines() if x]
    def test_pressure_cases_are_authored_not_measured(self):
        cases=self.cases(); self.assertGreaterEqual(len(cases),18)
        self.assertEqual(len(cases),len({c['id'] for c in cases}))
        for c in cases:
            self.assertEqual(c['provenance'],'authored synthetic fixture'); self.assertEqual(c['execution_status'],'Not Run')
            for key in ('source_note','request','expected_checks','must_not'):
                self.assertTrue(c[key])
    def test_every_new_rule_has_pressure_cases(self):
        rules={r for c in self.cases() for r in c['rules']}
        self.assertTrue(set('R51 R52 R53 R54 R55 R56'.split()).issubset(rules))
    def test_versioned_auditor_changes_since_safeguards_snapshot(self):
        p=S/'provenance/safeguards-map.v2.3.4.json';self.assertTrue(p.exists())
        expected=json.loads(p.read_text())['unchanged_auditor_hashes']
        self.assertEqual(expected['audit_figures.py'],'17b4723d52f64e45bb02b95abfb3b457f74a5c0b44e7fa44b385210bd31acd7f')
        expected['audit_figures.py']='45624bb828f2b5347df5c2dc491bb17913fdca4ee17512c3982e039d8166c6d6'
        self.assertEqual(expected['audit_full_paper.py'],'4f511cf861a8b866a80d0bfa1d786812b6ee0a5a262c6a9476b536b0b2d942f3')
        expected['audit_full_paper.py']='2317160ec4a6fbd05f82e84e5c0ab983e9a4f750351951fe14dcffcef9382638'
        self.assertEqual(expected['audit_docx.py'],'c566b7a6576fad31d77c84956a5094391b91997953cf9650f132ebc5ac035141')
        expected['audit_docx.py']='064f195b106bcc5bed5503f483e6e8526d2a786ae93f64c305aa4e9a4ded38a6'
        self.assertEqual(expected['lint_manuscript.py'],'c4ff523ef809e3a959aaf490e5a90d9ca1b2bef04813375d9878da77244fee2a')
        expected['lint_manuscript.py']='038ec13ecc94ed3f252ad9973885cfec97e6f74867b16fd1af5ab38b05a769ca'
        self.assertEqual(expected['review_revision.py'],'03f7dbe8e8f229c94924ee29b38a7151cd82b389c7b9e77916fb3ff1032494d6')
        expected['review_revision.py']='cf5fc8848e8f620ead6c582b03b51efcdde19899aa72d11c25fe55d05c5aba3c'
        expected['publication_audit.py']='223148a816c95b1dc551b768621d82c2a4b7fe38fad5cdcf9d65ae554c8d47d9'
        actual={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in (S/'scripts').glob('*.py')}
        self.assertEqual(actual,expected)
    def test_new_rule_fingerprints(self):
        rows=self.mapping()['new_rule_fingerprints']
        self.assertEqual(len(rows),12)
        for r in rows:
            t=(S/r['file']).read_text();ms=list(re.finditer(r'^## (R\d\d)\b.*$',t,re.M))
            blocks={m[1]:t[m.start():ms[i+1].start() if i+1<len(ms) else len(t)].strip() for i,m in enumerate(ms)}
            self.assertEqual(hashlib.sha256(blocks[r['rule']].encode()).hexdigest(),r['sha256'])
    def test_runtime_budget(self):
        self.assertLessEqual(len((S/'SKILL.md').read_text().split()),1000)
if __name__=='__main__': unittest.main()
