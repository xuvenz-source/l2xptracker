"""Independent geometry and mask parity for the shared loot decoder."""
import unittest
from unittest.mock import patch
import numpy as np
from shared_item import _item_masks,_aligned_item_layout,_strict_layout,partial_item_fields
from chat_native import parts
from paired_glyphs import THRESHOLDS
from test_yellow_loot_06321 import rows

def original_masks(row,kind):
    r,g,b=row.astype(np.int16).transpose(2,0,1)
    if kind=='item':
        return tuple((r<90)&(b<90)&(g-r>=120)&(g-b>=120)&(g>=t) for t in THRESHOLDS[kind])
    return tuple((r>=t)&(g>=t)&(b<100) for t in THRESHOLDS[kind])

def original_layout(row,kind):
    if kind not in ('item','adena') or getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 11<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:
        return None
    masks=[]
    for mask in original_masks(row,kind):
        if mask[0].any() or mask[-1].any() or mask[:,0].any() or mask[:,-1].any():return None
        ys=np.flatnonzero(mask.any(1))
        if not len(ys) or int(ys[-1]-ys[0])+1 not in (9,12):return None
        masks.append((int(ys[0]),mask[ys[0]:ys[-1]+1]))
    (y1,low),(y2,high)=masks
    if y1!=y2 or low.shape!=high.shape or np.any(high & ~low):return None
    spans=parts(low,4)
    if spans!=parts(high,4):return None
    if any(not 4<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])):return None
    return low,high,spans

class SharedItemLayoutTests(unittest.TestCase):
    def test_colour_masks_match_original_across_dtypes_and_noncontiguous_views(self):
        rng=np.random.default_rng(6346)
        for dtype in (np.uint8,np.int16,np.float32):
            for h in (11,17,40):
                row=rng.integers(0,256,(h,345,3),dtype=np.uint8).astype(dtype)
                for view in (row,row[:,::-1],row[:,::2]):
                    for kind in ('item','adena'):
                        for old,new in zip(original_masks(view,kind),_item_masks(view,kind)):
                            np.testing.assert_array_equal(old,new)

    def test_aligned_layout_matches_original_on_recorded_and_altered_rows(self):
        accepted=0
        for _,row in rows():
            green=row[:,:,[2,1,0]].copy()
            green[:,:,2]=0
            for kind,base in (('adena',row),('item',green)):
                damaged=base.copy();damaged[0,0]=(255,255,0) if kind=='adena' else (0,255,0)
                for sample in (base,base[:,::-1],base[:,30:],np.zeros_like(base),damaged):
                    old=original_layout(sample,kind);new=_aligned_item_layout(sample,kind)
                    if old is None:self.assertIsNone(new);continue
                    accepted+=1
                    self.assertIsNotNone(new)
                    self.assertEqual(old[2],new[2])
                    for a,b in zip(old[:2],new[:2]):np.testing.assert_array_equal(a,b)
                    line=' '.join('x' for _ in old[2])
                    self.assertEqual(_strict_layout(sample,kind,line)[2:],(old[2],line.split()))
                    self.assertIsNone(_strict_layout(sample,kind,line+' x'))
        self.assertGreater(accepted,0)

    def test_partial_read_does_not_decode_leading_name_twice(self):
        from chat_glyphs import decode_word
        _,row=list(rows())[1]
        layout=_aligned_item_layout(row,'adena')
        self.assertIsNotNone(layout)
        low,high,spans=layout
        self.assertGreaterEqual(len(spans),4)
        first_a,first_b=spans[3]
        first=low[:,first_a:first_b]
        with patch('shared_item.decode_word',wraps=decode_word) as read:
            fields=partial_item_fields(row,'adena')
        self.assertIsNotNone(fields)
        # Every low/high pair is decoded once; the first name token was
        # already decoded to establish whether it is a quantity.
        self.assertLessEqual(read.call_count,2*len(spans))
