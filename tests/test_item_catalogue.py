import io
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from compile_item_icons import HOST,parse_page,compile_catalogue,checked_png,Site,ICON_LIMIT
from inventory_tiles import ItemIcons,import_item_icon


def icon(color):
    stream=io.BytesIO()
    Image.new('RGBA',(32,32),color).save(stream,format='PNG')
    return stream.getvalue()


def row(slug,name,art):
    return f'<tr><td><a href="/s/icons/{art}.png"><img src="/s/icons/{art}.png"></a></td><td><a href="/c1/items/{slug}">{name}</a><span>D</span></td></tr>'


class FixtureSite:
    def __init__(self,repeat=False):
        first=row('ore','Iron Ore','ore')+row('a','Thread','thread')+row('amb1','Ambiguous','ore')
        second=row('b','thread','thread')+row('amb2','Ambiguous','other')+row('c','Bone','bone')
        self.pages={HOST+'/c1/items':('1 - 3 of 6'+first+'<a href="?p=2">Next</a>').encode(),
                    HOST+'/c1/items?p=2':('4 - 6 of 6'+(first if repeat else second)).encode()}
        self.icons={HOST+'/s/icons/'+name+'.png':icon(color) for name,color in
                    [('ore','gray'),('thread','white'),('other','red'),('bone','gray')]}
        self.calls=[]
    def get(self,url,limit):
        self.calls.append(url)
        return (self.pages|self.icons)[url]


class CatalogueTests(unittest.TestCase):
    def test_parse_same_row_and_relative_pagination(self):
        html='1 - 2 of 4'+row('ore','Iron &amp; Ore','ore')+'<a href="?p=2">Next</a>'
        html+='<tr><a href="/c1/items/bad">Bad</a><img src="https://other.example/s/icons/a.png"></tr>'
        rows,pages,skipped,summary=parse_page(html,'c1')
        self.assertEqual(rows,[(HOST+'/c1/items/ore','Iron & Ore',HOST+'/s/icons/ore.png')])
        self.assertEqual(pages,{2});self.assertEqual(skipped,1);self.assertEqual(summary,(1,2,4))

    def test_literal_apostrophe_slugs_and_unmapped_rows(self):
        html="1 - 3 of 3"+row("apprentice's_wand","Apprentice's Wand","wand")
        html+=row("apprentice's_rod","Apprentice's Rod","rod")
        html+=row("unsupported/nested","Unknown","unknown")
        rows,pages,skipped,summary=parse_page(html,'c1')
        self.assertEqual([r[1] for r in rows],["Apprentice's Wand","Apprentice's Rod"])
        self.assertEqual(skipped,1)
        self.assertEqual(summary,(1,3,3))

    def test_dual_sword_slugs_and_path_segment_punctuation(self):
        names=[('elven_sword*sword_of_revolution','Elven Sword*Sword of Revolution'),
               ('elven_sword*elven_long_sword','Elven Sword*Elven Long Sword'),
               ('sword_of_revolution*sword_of_revolution','Sword of Revolution*Sword of Revolution'),
               ('recipe%3A_test','Recipe: Test'),('a@b','A@B')]
        html='1 - 5 of 5'+''.join(row(slug,name,'dual') for slug,name in names)
        rows,links,skipped,summary=parse_page(html,'c1')
        self.assertEqual([(r[0].rsplit('/',1)[-1],r[1]) for r in rows],names)
        self.assertEqual(skipped,0)
        self.assertEqual(summary,(1,5,5))
        self.assertEqual(len({r[2] for r in rows}),1)

    def test_compile_dedup_ambiguity_cache_and_manual_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            manual=root/'manual.png';manual.write_bytes(icon('blue'))
            import_item_icon(root,'Iron Ore',manual)
            original=(root/'manifest.json').read_bytes()
            site=FixtureSite()
            report=compile_catalogue(site,root,'c1')
            self.assertEqual((report['item_records'],report['mapped_names'],report['ambiguous_names'],report['unique_images']),(6,3,1,3))
            self.assertEqual((root/'manifest.json').read_bytes(),original)
            loaded=ItemIcons(root)
            self.assertEqual(loaded.image('Iron Ore').getpixel((0,0)),(0,0,255,255))
            self.assertEqual(loaded.image('Thread').getpixel((0,0)),(255,255,255,255))
            self.assertIsNone(loaded.image('Ambiguous'))
            self.assertIsNotNone(loaded.image('Bone'))
            again=FixtureSite();compile_catalogue(again,root,'c1')
            self.assertEqual(again.calls,[HOST+'/c1/items',HOST+'/c1/items?p=2'])

    def test_missing_artwork_keeps_other_names_and_rejects_uncertain_alias(self):
        from urllib.error import HTTPError
        class Missing(FixtureSite):
            def get(self,url,limit):
                if url.endswith('/other.png'):
                    raise HTTPError(url,404,'Not Found',None,None)
                return super().get(url,limit)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);report=compile_catalogue(Missing(),root,'c1')
            self.assertEqual(report['item_records'],6)
            self.assertEqual(report['unavailable_icon_urls'],1)
            self.assertEqual(report['unavailable_item_records'],1)
            self.assertEqual(report['unavailable_names'],1)
            self.assertEqual(report['mapped_names'],3)
            records=json.loads((root/'catalogue/c1/provenance.json').read_text())['records']
            missing=[r for r in records if r['file'] is None]
            self.assertEqual(len(missing),1)
            self.assertEqual(missing[0]['missing_http_status'],404)
            icons=ItemIcons(root)
            self.assertIsNone(icons.image('Ambiguous'))
            self.assertIsNotNone(icons.image('Iron Ore'))

    def test_access_denial_or_throttling_does_not_activate_catalogue(self):
        from urllib.error import HTTPError
        for code in (403,429,503):
            class Denied(FixtureSite):
                def get(self,url,limit):
                    if url.endswith('.png'):raise HTTPError(url,code,'blocked',None,None)
                    return super().get(url,limit)
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                with self.assertRaises(HTTPError):compile_catalogue(Denied(),root,'c1')
                self.assertFalse((root/'active-catalogue.json').exists())

    def test_repeated_page_cannot_activate_partial_catalogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(ValueError):compile_catalogue(FixtureSite(True),root,'c1')
            self.assertFalse((root/'active-catalogue.json').exists())

    def test_incomplete_listing_never_activates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);site=FixtureSite()
            site.pages[HOST+'/c1/items']=site.pages[HOST+'/c1/items'].replace(b'<a href="?p=2">Next</a>',b'')
            with self.assertRaisesRegex(ValueError,'Missing next page'):compile_catalogue(site,root,'c1')
            self.assertFalse((root/'active-catalogue.json').exists())

    def test_bad_png_rejected(self):
        with self.assertRaises(OSError):checked_png(b'<html>challenge</html>')
        with self.assertRaises(ValueError):checked_png(self.large_png())
    @staticmethod
    def large_png():
        stream=io.BytesIO()
        Image.new('RGB',(257,1)).save(stream,format='PNG')
        return stream.getvalue()

    def test_robots_disallow_and_invalid_response(self):
        from unittest.mock import patch
        with patch.object(Site,'_get',return_value=b'User-agent: *\nDisallow: /s/icons/\n') as fetch:
            site=Site(2)
            with self.assertRaises(PermissionError):site.get(HOST+'/s/icons/a.png',ICON_LIMIT)
            self.assertEqual(fetch.call_count,1)
        with patch.object(Site,'_get',return_value=b'<html>challenge</html>'):
            with self.assertRaises(ValueError):Site(2)

    def test_inactive_and_invalid_catalogue_preserve_local_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);site=FixtureSite()
            compile_catalogue(site,root,'c1')
            (root/'active-catalogue.json').write_text(json.dumps({'chronicle':'../c1'}))
            self.assertIsNone(ItemIcons(root).image('Thread'))


if __name__=='__main__':unittest.main()
