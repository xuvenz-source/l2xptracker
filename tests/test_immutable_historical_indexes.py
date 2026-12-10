"""Cached historical glyph indexes are read-only; research overlays are detached."""
import unittest
import numpy as np
from chat_glyphs import glyph_index,inventory,decode_word
from paired_glyphs import profile_index,THRESHOLDS,add_yellow_variants
from item_glyphs import glyph_index as item_index,descender_index,GLYPHS,DESCENDER_GLYPHS
from glyph_core import add_variants,unpack_mask,distinct_spellings
from immutable_glyph_index import mutable_index_copy,frozen_index

class HistoricalIndexTests(unittest.TestCase):
    def test_pooled_exclusions_preserve_exact_labels_and_width_order(self):
        for height in (9,12):
            for exclude in (None,*inventory()):
                expected={}
                for profile,thresholds in inventory().items():
                    if profile==exclude:continue
                    for labels in thresholds.values():add_variants(expected,labels,height)
                actual=glyph_index(height,exclude)
                self.assertEqual(actual,expected)
                self.assertEqual(list(actual),list(expected))
                for w,bucket in expected.items():
                    self.assertEqual(list(actual[w]),list(bucket))

    def test_all_threshold_and_legacy_item_indexes_keep_their_shapes(self):
        for p,ts in THRESHOLDS.items():
            for t in ts:
                for h in (9,12):
                    expected={}
                    add_variants(expected,inventory()[p][str(t)],h)
                    if p=='adena':add_yellow_variants(expected,h,t)
                    self.assertEqual(profile_index(p,t,h),expected)
        for t in (230,250):
            expected={}
            for label,variants in GLYPHS[t].items():
                for w,bits in variants:expected.setdefault(w,{}).setdefault(bytes.fromhex(bits),set()).add(label)
            self.assertEqual(item_index(t),expected)
            padded={}
            for w,bucket in expected.items():
                for key,labels in bucket.items():
                    bits=np.packbits(np.pad(unpack_mask(key,9,w),((0,3),(0,0)))).tobytes()
                    padded.setdefault(w,{}).setdefault(bits,set()).update(labels)
            for label,variants in DESCENDER_GLYPHS[t].items():
                for w,bits in variants:padded.setdefault(w,{}).setdefault(bytes.fromhex(bits),set()).add(label)
            self.assertEqual(descender_index(t),padded)

    def test_base_is_read_only_and_overlay_is_detached(self):
        for base in (glyph_index(9),profile_index('adena',180,9),item_index(230),descender_index(250)):
            w=next(iter(base));bits=next(iter(base[w]));labels=base[w][bits]
            with self.assertRaises(TypeError):base[w]={}
            with self.assertRaises(TypeError):base[w][bits]={'fake'}
            with self.assertRaises(AttributeError):labels.add('fake')
            overlay=mutable_index_copy(base)
            overlay[w][bits].add('fake')
            self.assertNotIn('fake',base[w][bits])
            self.assertEqual(frozen_index(base,overlay,preserve_existing=True),base)
            self.assertIn('fake',frozen_index(base,overlay,preserve_existing=False)[w][bits])

    def test_interned_labels_and_ambiguity(self):
        base=glyph_index(9)
        interned={}
        for bucket in base.values():
            for labels in bucket.values():
                if labels in interned:self.assertIs(labels,interned[labels])
                else:interned[labels]=labels
        self.assertLess(len(interned),sum(map(len,base.values())))
        mask=np.ones((9,1),bool);key=np.packbits(mask).tobytes()
        conflict=frozen_index({1:{key:{'I','l'}}},{},preserve_existing=False)
        self.assertEqual(set(distinct_spellings(mask,conflict)),{'I','l'})

if __name__=='__main__':unittest.main()
