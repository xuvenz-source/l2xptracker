import unittest
import numpy as np
from glyph_core import add_variants
from chat_native import colour_mask
from numeric_templates import classify_array,classify_digit,digit_index,library

class RecognitionEfficiencyTests(unittest.TestCase):
    def test_packed_index_padding_and_tail_bits(self):
        rng=np.random.default_rng(6332)
        for height in (9,12):
            labels={'a':[],'b':[]}
            for h in range(1,height+1):
                for w in range(1,14):
                    raw=rng.integers(0,256,(h*w+7)//8+1,dtype=np.uint8).tobytes()
                    labels['a'].append((h,w,raw.hex()))
                    labels['b'].append((h,w,raw[:-1].hex()))
            actual={};expected={}
            add_variants(actual,labels,height)
            for label,variants in labels.items():
                for h,w,raw in variants:
                    mask=np.unpackbits(np.frombuffer(bytes.fromhex(raw),np.uint8),count=h*w).reshape(h,w)
                    packed=np.packbits(np.pad(mask,((0,height-h),(0,0)))).tobytes()
                    expected.setdefault(w,{}).setdefault(packed,set()).add(label)
            self.assertEqual(actual,expected)

    def test_incomplete_glyph_records_are_rejected(self):
        for raw in ('','00'):
            with self.assertRaisesRegex(ValueError,'Incomplete packed glyph'):
                add_variants({}, {'a':[(9,3,raw)]},12)

    def test_digit_scoring_matches_original_on_verified_and_damaged_masks(self):
        rng=np.random.default_rng(6332)
        self.assertIsNotNone(digit_index())
        masks=[]
        for templates in library()['digits'].values():
            for glyph in templates:
                masks.append(glyph)
                for i in rng.choice(glyph.size,min(12,glyph.size),replace=False):
                    altered=glyph.copy();altered.flat[i]=not altered.flat[i]
                    masks.append(altered)
        for w in (5,6,7):
            masks.extend(rng.random((12,w))<.35 for _ in range(30))
            masks.extend([np.zeros((12,w),bool),np.ones((12,w),bool)])
        for glyph in masks:
            for strict in (False,True):
                self.assertEqual(classify_digit(*glyph.shape,np.packbits(glyph).tobytes(),strict),
                                 classify_array(glyph,strict))

    def test_colour_mask_matches_original_signed_arithmetic(self):
        rng=np.random.default_rng(6332)
        rgb=rng.integers(0,256,(23,345,3),dtype=np.uint8)
        for row in (rgb,rgb[:,::-2],rgb.astype(np.int32)-100):
            r,g,b=row.astype(np.int16).transpose(2,0,1)
            for t in (0,100,180,195,230,235,245,250,255):
                for kind,expected in (
                    ('xp',(r>=t)&(b>=t)&(g<100)),
                    ('adena',(r>=t)&(g>=t)&(b<100)),
                    ('shot',(r<90)&(g>=120)&(b>=t)&(b-r>=120))):
                    np.testing.assert_array_equal(colour_mask(row,kind,t),expected)
