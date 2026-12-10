"""Observed numeric pair tests using original foreground and exact shape controls."""
import unittest
from unittest.mock import patch
import numpy as np
from glyph_core import unpack_mask
from observed_numeric_pairs import decode_field,numeric_index
from reward_digit_audit import inspect_observed_fields
from test_06356_final_evidence import masks

def shape(bits,h,w):
    return unpack_mask(bytes.fromhex(bits),h,w)

class ObservedNumericTests(unittest.TestCase):
    def setUp(self):
        numeric_index.cache_clear()
        self.addCleanup(numeric_index.cache_clear)

    def test_original_numeric_pairs_without_legacy_veto(self):
        with patch('observed_numeric_pairs.profile_index',return_value={}),patch('observed_numeric_pairs.legacy_numeric_index',return_value={}):
            xp=inspect_observed_fields(masks('xp'),'xp')
            self.assertEqual(xp['status'],'inspected')
            self.assertEqual([f['baseline']['value'] for f in xp['fields']],[1622,82])
            self.assertEqual([f['temporal']['value'] for f in xp['fields']],[1622,82])
            adena=inspect_observed_fields(masks('adena'),'adena')
            self.assertEqual(adena['fields'][0]['baseline']['value'],387)

    def test_temporal_eight_variants_and_profile_isolation(self):
        with patch('observed_numeric_pairs.profile_index',return_value={}),patch('observed_numeric_pairs.legacy_numeric_index',return_value={}):
            low=shape('746287463070',9,5);high=shape('746283463060',9,5)
            self.assertIsNone(decode_field(low,high,'sp')[0])
            self.assertEqual(decode_field(low,high,'sp',temporal=True),(8,'verified'))
            self.assertIsNone(decode_field(low,high,'adena',temporal=True)[0])

    def test_invalid_grouping_and_unknown_punctuation_abstain(self):
        with patch('observed_numeric_pairs.profile_index',return_value={}),patch('observed_numeric_pairs.legacy_numeric_index',return_value={}):
            lo,hi=masks('xp')
            a,b=(m[4:16,133:162].copy() for m in (lo,hi))
            self.assertEqual(decode_field(a,b,'xp'),(1622,'verified'))
            for x,y in ((a[:,:22],b[:,:22]),): # exact 1,62; invalid grouping
                self.assertEqual(decode_field(x,y,'xp'),(None,'numeric_grammar'))
            a[11,6]=b[11,6]=True
            self.assertIsNone(decode_field(a,b,'xp')[0])
            self.assertIsNone(decode_field(a,b,'sp')[0])

    def test_legacy_label_conflict_retains_veto(self):
        lo=shape('746287463060',9,5);hi=shape('746203463060',9,5)
        with patch('observed_numeric_pairs.profile_index',return_value={}),patch('observed_numeric_pairs.legacy_numeric_index',side_effect=[{5:{bytes.fromhex('746287463060'):{'3'}}},{}]):
            self.assertEqual(decode_field(lo,hi,'sp'),(None,'ambiguous_segmentation'))

    def test_threshold_geometry_and_non_nested(self):
        lo,hi=masks('xp')
        high=hi.copy();high[0,0]=True
        self.assertEqual(inspect_observed_fields((lo,high),'xp')['status'],'non_nested')
        high=hi.copy();high[4:16,133:162]=False
        self.assertIn(inspect_observed_fields((lo,high),'xp')['status'],('word_spacing','threshold_geometry'))

    def test_real_numeric_corpus_is_valid(self):
        for field in ('xp','sp','adena'):
            for temporal in (False,True):
                a,b,pairs=numeric_index(field,temporal)
                self.assertTrue(pairs)
                for w,values in pairs.items():
                    for (lo,hi),labels in values.items():
                        self.assertTrue(labels<=a[w][lo] and labels<=b[w][hi])

    def test_bound_numeric_replay_scores_fields_not_complete_rewards(self):
        import hashlib,io,tempfile,zipfile
        from pathlib import Path
        from PIL import Image
        from glyph_pair_replay import numeric_labels,replay
        self.assertEqual(numeric_labels('xp','You have acquired 1,622 XP and 82 SP.'),dict(xp=1622,sp=82))
        self.assertIsNone(numeric_labels('xp','You have acquired 16,22 XP and 82 SP.'))
        self.assertIsNone(numeric_labels('xp','You have acquired 1622 XP and 82 SPx'))
        lo,hi=masks('xp')
        rgb=np.zeros((*lo.shape,3),np.uint8)
        rgb[lo]=(235,0,235);rgb[hi]=(245,0,245)
        image=io.BytesIO();Image.fromarray(rgb).save(image,format='PNG')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'evidence.zip'
            with zipfile.ZipFile(path,'w') as z:z.writestr('row-01/raw.png',image.getvalue())
            doc=dict(schema=1,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                     rows={'row-01':dict(profile='xp',text='You have acquired 1,622 XP and 82 SP.',cohort='control')})
            with patch('observed_numeric_pairs.profile_index',return_value={}),patch('observed_numeric_pairs.legacy_numeric_index',return_value={}):
                result=replay(path,doc)
            self.assertEqual(result['row_counts'],[])
            self.assertEqual(len(result['field_counts']),4)
            self.assertTrue(all(row['outcome']=='correct' for row in result['field_counts']))

if __name__=='__main__':unittest.main()
