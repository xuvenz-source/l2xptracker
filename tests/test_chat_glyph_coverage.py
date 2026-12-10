import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
from chat_glyph_coverage import ChatGlyphCoverage,inspect_green_row
from observed_glyph_pairs import inspect_row
from glyph_pair_replay import replay
from test_reviewed_06354_foregrounds import cases
from test_observed_glyph_pairs import image
from test_06356_final_evidence import masks


class ChatGlyphCoverageTests(unittest.TestCase):
    def test_same_shape_never_pools_colour_profiles(self):
        m=np.ones((9,3),bool)
        result=[dict(candidate=None,reason='no_common_segmentation')]
        c=ChatGlyphCoverage()
        with patch('chat_glyph_coverage.review_indexes',return_value=({},{},{})):
            for p in ('item','adena','consumable'):
                c.inspect((m,m,[(0,3)]),p,result,sample_id='row-01')
        rows=[p['review_queue']['entries'][0] for p in c.summary()['profiles'].values()]
        self.assertEqual(len({r['id'] for r in rows}),3)
        self.assertTrue(all(r['status']=='missing_both' for r in rows))

    def test_green_independent_agreement_is_not_missing_pair(self):
        m=np.ones((9,1),bool);key=np.packbits(m).tobytes()
        a={1:{key:{'private'}}}
        c=ChatGlyphCoverage()
        result=[dict(candidate=None,reason='ambiguous_segmentation')]
        with patch('chat_glyph_coverage.review_indexes',return_value=(a,a,{})):
            c.inspect((m,m,[(0,1)]),'item',result)
            c.inspect((m,m,[(0,1)]),'adena',result)
        p=c.summary()['profiles']
        self.assertEqual(p['item']['failed_word_runs'],{'independent_agreement':1})
        self.assertEqual(p['item']['review_queue']['total'],0)
        self.assertEqual(p['adena']['review_queue']['entries'][0]['status'],'unwitnessed_pair')
        self.assertNotIn('private',json.dumps(p))

    def test_retained_green_and_observed_rows_preserve_read_results(self):
        c=ChatGlyphCoverage();n=0
        for source,i,kind,label,row,_,_ in cases():
            if kind!='item':continue
            baseline=inspect_green_row(row)
            self.assertEqual(inspect_green_row(row,coverage=c,sample_id=f'{source}/{i}'),baseline)
            n+=1
        self.assertEqual(n,3)
        for name,p in (('insignia','adena'),('shot','consumable')):
            row=image(masks(name),p)
            baseline=inspect_row(row,p,temporal=True)
            self.assertEqual(inspect_row(row,p,temporal=True,coverage=c,sample_id=name),baseline)
        profiles=c.summary()['profiles']
        self.assertEqual([profiles[p]['samples'] for p in ('item','adena','consumable')],[3,1,1])
        self.assertNotIn('Animal Bone',json.dumps(profiles))

    def test_invalid_geometry_counted_without_glyph_search(self):
        c=ChatGlyphCoverage();row=np.zeros((17,345,3),np.uint8)
        with patch('chat_glyph_coverage.review_indexes',side_effect=AssertionError('must not search')):
            self.assertEqual(inspect_green_row(row,coverage=c)['status'],'glyph_height')
            self.assertEqual(inspect_row(row,'consumable',coverage=c)['status'],'empty')
        p=c.summary()['profiles']
        self.assertEqual(p['item']['rows'],{'glyph_height':1})
        self.assertEqual(p['consumable']['rows'],{'empty':1})

    def test_bound_replay_opt_in_and_green_profile(self):
        row=next(row for _,_,kind,_,row,_,_ in cases() if kind=='item')
        blue=image(masks('shot'),'consumable')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'rows.zip'
            with zipfile.ZipFile(path,'w') as z:
                for key,r in (('row-01',row),('row-02',blue)):
                    b=io.BytesIO();Image.fromarray(r).save(b,format='PNG')
                    z.writestr(key+'/raw.png',b.getvalue())
            labels=dict(schema=1,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),rows={
                'row-01':dict(profile='item',text='You have earned Animal Bone.',cohort='control'),
                'row-02':dict(profile='consumable',text='Use Soulshot: D-Grade.',cohort='control')})
            baseline=replay(path,labels)
            result=replay(path,labels,glyph_coverage=True)
        self.assertIn('independent',baseline['details'][0])
        self.assertEqual(result['chat_glyph_review']['profiles']['item']['samples'],1)
        self.assertEqual(result['chat_glyph_review']['profiles']['consumable']['samples'],1)
        result.pop('chat_glyph_review');result.pop('numeric_glyph_review')
        self.assertEqual(result,baseline)
