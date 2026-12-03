import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sync_prts import fields, clean, parse, parse_responses, templates
from validate_data import validate
class ParserTests(unittest.TestCase):
    def test_nested_and_multiline(self):
        f=fields('x|干员=甲|特质1=<获得时>{{color|red|+2}}<br>第二行|原型=乙')
        self.assertEqual(f['原型'],'乙'); self.assertEqual(clean(f['特质1']),'<获得时>+2\n第二行')
    def test_reject_unknown_bond(self):
        text='=== 核心盟约 ===\n{{卫戍协议/盟约|盟约=甲|人数=1|效果=效果}}\n{{color|x|Ⅰ}}阶干员\n{{卫戍协议/参战干员|干员=乙|盟约1=不存在}}'
        with self.assertRaisesRegex(ValueError,'Unresolved'): parse(text,{'wikiBaseUrl':'https://example.com','wikiPageTitle':'a','datasetId':'x'},1)
    def test_real_page_fixture(self):
        text=(Path(__file__).resolve().parents[2]/'data/fixtures/prts-minimal.wikitext').read_text()
        bonds, operators, _ = parse(text, {'wikiBaseUrl':'https://prts.wiki','wikiPageTitle':'卫戍协议：盟约/PRTS盟约记录','datasetId':'fixture','displayName':'fixture'}, 449018)
        self.assertEqual(operators[0]['name'], '讯使')
        self.assertEqual(operators[0]['tier'], 1)
        self.assertEqual(len(operators[0]['additionalBondIds']), 1)
        self.assertIn('获得时', operators[0]['normalTrait'])
    def test_empty_snapshot_is_invalid(self): self.assertTrue(validate([],[],{'counts':{'bonds':0,'operators':0}}))
class SplitSourceTests(unittest.TestCase):
    def setUp(self):
        self.config={'wikiBaseUrl':'https://prts.wiki','wikiPageTitle':'test',
                     'wikiPageTitles':['test/bonds','test/operators'],
                     'datasetId':'fixture','displayName':'fixture'}
        self.bonds='=== 核心盟约 ===\n{{卫戍协议/盟约\n|盟约=测试盟约|人数=1|效果={{color|red|效果}}}}'
        self.operators='\n'.join('{{color|x|'+tier+'}}阶干员\n{{卫戍协议/参战干员|干员=测试'+tier+'|盟约1=测试盟约}}' for tier in 'ⅠⅡⅢⅣⅤⅥ')

    def response(self, title, text, revision):
        return {'query':{'pages':{'1':{'title':title,'revisions':[{'revid':revision,'slots':{'main':{'*':text}}}]}}}}

    def sources(self):
        return [self.response('test/bonds',self.bonds,10),self.response('test/operators',self.operators,20)]

    def test_multiline_template_and_split_provenance(self):
        bonds, operators, meta=parse_responses(list(reversed(self.sources())),self.config)
        self.assertEqual(len(bonds),1)
        self.assertEqual(len(operators),6)
        self.assertEqual(bonds[0]['effectText'],'效果')
        self.assertTrue(bonds[0]['sourceUrl'].endswith('/bonds'))
        self.assertTrue(operators[0]['sourceUrl'].endswith('/operators'))
        self.assertEqual([p['revisionId'] for p in meta['sourcePages']],[10,20])
        self.assertEqual(validate(bonds,operators,meta),[])

    def test_missing_wrong_duplicate_sources_fail(self):
        for sources in (self.sources()[:1],self.sources()*2,
                        [self.response('other-season',self.bonds,10),self.sources()[1]]):
            with self.subTest(sources=sources), self.assertRaises(ValueError):
                parse_responses(sources,self.config)

    def test_incomplete_tiers_fail(self):
        self.operators=self.operators.split('\n')[:2]
        self.operators='\n'.join(self.operators)
        with self.assertRaisesRegex(ValueError,'tiers'):
            parse_responses(self.sources(),self.config)

    def test_comments_are_not_records(self):
        self.bonds+='<!--{{卫戍协议/盟约|盟约=测试盟约|效果=旧}}-->'
        bonds,_,_=parse_responses(self.sources(),self.config)
        self.assertEqual(len(bonds),1)

    def test_similarly_named_template_is_not_a_record(self):
        self.assertEqual(list(templates('{{卫戍协议/盟约其他|x=1}}','卫戍协议/盟约')),[])

if __name__=='__main__': unittest.main()
