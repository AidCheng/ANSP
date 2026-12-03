import sys, unittest, tempfile, json
from unittest.mock import patch
import contextlib, io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sync_images import extract, extension
import sync_images
class ImageTests(unittest.TestCase):
    def test_extract_verified_links(self):
        html='''<script>{"wgRevisionId":12}</script><table><tr><td><img src="https://media.prts.wiki/icon.png"><b>炎</b>激活所需人数</td></tr></table><a title="讯使"><img id="charicon" src="https://media.prts.wiki/portrait.png"></a>'''
        bonds=[{'id':'x','name':'炎'}]; operators=[{'id':'y','name':'讯使','tier':1}]
        mapping,errors=extract(html,bonds,operators,12)
        self.assertEqual(mapping['bond:x'],'https://media.prts.wiki/icon.png');self.assertEqual(mapping['operator:y'],'https://media.prts.wiki/portrait.png');self.assertEqual(errors,[])
        with self.assertRaises(ValueError): extract(html,bonds,operators,13)
    def test_ambiguous_image_is_not_guessed(self):
        html='''<script>{"wgRevisionId":12}</script><a title="讯使"><img id="charicon" src="a"></a><a title="讯使"><img id="charicon" src="b"></a>'''
        mapping,errors=extract(html,[],[{'id':'y','name':'讯使','tier':1}],12)
        self.assertNotIn('operator:y',mapping);self.assertEqual(len(errors),1)
    def test_image_validation(self):
        self.assertEqual(extension(b'\x89PNG\r\n\x1a\nrest'),'.png')
        with self.assertRaises(ValueError): extension(b'<html>error</html>')
    def test_split_html_sources_are_checked_independently(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); data=root/'public/data'; data.mkdir(parents=True)
            (root/'data/reports').mkdir(parents=True)
            pages=[{'url':'https://prts.wiki/w/bonds','revisionId':10},
                   {'url':'https://prts.wiki/w/operators','revisionId':20}]
            for name, value in [('bonds',[{'id':'b','name':'炎','sourceUrl':pages[0]['url']}]),
                                ('operators',[{'id':'o','name':'讯使','tier':1,'sourceUrl':pages[1]['url']}]),
                                ('metadata',{'sourcePages':pages,'counts':{}})]:
                (data/(name+'.json')).write_text(json.dumps(value))
            first=root/'b.html'; second=root/'o.html'
            first.write_text('<script>{"wgRevisionId":10}</script><table><tr><td><img src="https://media.prts.wiki/i.png"><b>炎</b>激活所需人数</td></tr></table>')
            second.write_text('<script>{"wgRevisionId":20}</script><a title="讯使"><img id="charicon" src="https://media.prts.wiki/o.png"></a>')
            argv=['sync_images','--html',str(first),'--html',str(second),'--offline']
            with patch.object(sync_images,'ROOT',root), patch.object(sys,'argv',argv), patch.object(sync_images,'read_url',side_effect=AssertionError('network')), contextlib.redirect_stdout(io.StringIO()):
                sync_images.main()
                before=(data/'metadata.json').read_bytes()
                second.write_text('<script>{"wgRevisionId":99}</script>')
                with self.assertRaisesRegex(ValueError,'revision'):
                    sync_images.main()
                self.assertEqual((data/'metadata.json').read_bytes(),before)
            report=json.loads((root/'data/reports/images.json').read_text())
            self.assertEqual(report['sourcePages'],pages)
            self.assertEqual(len(report['errors']),2)
            self.assertTrue(all(e['reason']=='not available in verified cache' for e in report['errors']))

if __name__=='__main__': unittest.main()
