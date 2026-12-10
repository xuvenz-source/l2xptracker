"""11:49 evidence-driven regression checks; exact foreground groups."""
import unittest
import numpy as np
from glyph_core import unpack_mask
from observed_glyph_pairs import build_pair_index
from paired_glyphs import decode_observed_masks
from adena_digits_1053 import FOLLOWUP,decode
from item_glyph_data_1149 import RECORDS,NAME
from native_item_composition import observations,name_indexes,decode_name
from item_quantity import item_name_review_reason
from verified_rewards_06330 import PAIRS

class Evidence1149Tests(unittest.TestCase):
    def test_numeric_groups_compose_visually_confirmed_amounts(self):
        for records,expected in ((FOLLOWUP[:3],358),(FOLLOWUP[3:],468)):
            parts=[tuple(unpack_mask(bytes.fromhex(v),h,w) for v in (l,r))
                   for _,h,w,l,r in records]
            low,high=(np.concatenate([p for i,part in enumerate(parts) for p in
                       ([np.zeros((9,1),bool),part[k]] if i else [part[k]])],axis=1) for k in (0,1))
            a,b,pairs=build_pair_index(records,9)
            self.assertEqual(decode_observed_masks(low,high,'adena',4,lambda p,t,h:a if t==180 else b,pairs),(str(expected),'verified'))
            self.assertIn(decode(low,high)[0],(None,expected))

    def test_name_provenance_and_height_isolation(self):
        rows=[r for s,name,r in observations('item') if s=='1149/row-19']
        self.assertEqual(len(rows),12)
        for height in (9,12):
            full=name_indexes('item',height,None,False)[2]
            held=name_indexes('item',height,NAME,False)[2]
            # Other reviewed identities can now supply N. Verify
            # exclusion of this specific Silver Nugget foreground pair.
            _,h,w,lo,hi=next(r for r in rows if r[0]=='N')
            pair=next(iter(build_pair_index([('N',h,w,lo,hi)],height,allow_baseline_padding=height==12)[2][w]))
            self.assertNotIn(pair,held.get(w,{}))
            self.assertEqual(full[w][pair],{'N'})
        self.assertFalse(any(s=='1149/row-23' for s,_,_ in observations('item')))

    def test_observed_wrong_item_is_reviewed_not_rewritten(self):
        self.assertEqual(item_name_review_reason(('item','You','Bloody Age Insignia',1)),'observed_spelling')
        self.assertIsNone(item_name_review_reason(('item','You','Bloody Axe Insignia',1)))
        for expected in ('You have earned 358 Adena.','You have obtained 468 Adena.','You have earned Bloody Axe Insignia.'):
            self.assertIn(expected,PAIRS.values())
