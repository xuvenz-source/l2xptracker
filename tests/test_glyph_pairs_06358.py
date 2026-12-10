"""Exact interval extraction from retained 07:28 fixtures, not fresh training images."""
import unittest
import numpy as np
from glyph_data_06358 import RECORDS
from glyph_pairs_06358 import index,inspect
from observed_glyph_pairs import row_layout,observed_index
from shared_item import _item_layout_details
from test_06358_0728_rewards import FIXTURES,fixture
from paired_glyphs import THRESHOLDS,profile_index
from glyph_core import unpack_mask


class StagedGlyph06358Tests(unittest.TestCase):
    def test_every_record_matches_retained_pixels_and_word_edges(self):
        for record in FIXTURES:
            profile,text=record[:2];row=fixture(record)
            layout,reason=(row_layout(row,profile) if profile=='adena' else _item_layout_details(row,profile))
            self.assertIsNotNone(layout,reason)
            low,high,spans=layout[:3]
            self.assertEqual(len(spans),len(text.split()))
            for i,label,x,y,h,l,r in RECORDS[profile]:
                a,b=spans[i]
                self.assertIn(label,text.split()[i])
                self.assertLessEqual(y,b-a)
                self.assertTrue(x==0 or not low[:,a+x-1].any())
                self.assertTrue(y==b-a or not low[:,a+y].any())
                for mask,bits in zip((low,high),(l,r)):
                    part=mask[:,a+x:a+y]
                    self.assertTrue(part[:,0].any() and part[:,-1].any())
                    self.assertFalse(part[h:].any())
                    self.assertEqual(np.packbits(part[:h]).tobytes().hex(),bits)
        self.assertEqual(sum(map(len,RECORDS.values())),31)

    def test_staged_index_isolation_and_no_conflict_overwrite(self):
        for p in RECORDS:
            for h in (9,12):
                a,b,pairs=index(p,h,False)
                x,y,new=index(p,h,True)
                for old,current in ((a,x),(b,y),(pairs,new)):
                    for width,bucket in old.items():
                        for bits,labels in bucket.items():
                            self.assertTrue(labels<=current[width][bits])
                self.assertTrue(new)
                if p=='item':
                    self.assertFalse(pairs)
                    self.assertIs(a,profile_index(p,230,h))
                else:self.assertIs(pairs,observed_index(p,h,True)[2])
                for width,bucket in new.items():
                    for (lo,hi),labels in bucket.items():
                        self.assertTrue(labels<=x[width][lo])
                        self.assertTrue(labels<=y[width][hi])

    def test_retained_name_read_and_no_wrong_full_message(self):
        for record in FIXTURES:
            p,text=record[:2];row=fixture(record)
            before=inspect(row,p);after=inspect(row,p,expanded=True)
            self.assertIn(before['candidate'],(None,text))
            self.assertIn(after['candidate'],(None,text))
            if before['candidate'] is not None:self.assertEqual(after['candidate'],before['candidate'])
            for result in (before,after):
                for w,expected in zip(result['words'],text.split()):
                    self.assertIn(w['candidate'],(None,expected))
            print('06358 staged glyph replay',p,before,after)

    def test_wrong_colour_and_clipping_are_not_promoted(self):
        for record in FIXTURES:
            p,text=record[:2];row=fixture(record)
            self.assertIsNone(inspect(row,'item' if p=='adena' else 'adena',expanded=True)['candidate'])
            self.assertIsNone(inspect(row[5:],p,expanded=True)['candidate'])
