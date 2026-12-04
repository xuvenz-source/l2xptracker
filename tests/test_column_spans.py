"""Preserve the original exact column grouping policy."""
import unittest
import numpy as np
from chat_native import parts,column_spans
from paired_reward_glyphs import word_layouts

def original(mask,gap):
    xs=np.flatnonzero(mask.any(0))
    return [(int(g[0]),int(g[-1])+1) for g in np.split(xs,np.where(np.diff(xs)>gap)[0]+1) if len(g)]

class ColumnSpanTests(unittest.TestCase):
    def test_original_parity_on_empty_dense_sparse_and_reversed_masks(self):
        rng=np.random.default_rng(6346)
        count=0
        for h in (9,12,17):
            for w in (0,1,65,128,345,2048):
                for density in (0,.02,.1,.5,1):
                    mask=rng.random((h,w))<density
                    for view in (mask,mask[:,::-1]):
                        xs=np.flatnonzero(view.any(0));diff=np.diff(xs)
                        for gap in (0,1,2,3,4,5,9):
                            expected=original(view,gap)
                            self.assertEqual(parts(view,gap),expected)
                            self.assertEqual(column_spans(xs,gap,differences=diff),expected)
                            count+=1
        self.assertEqual(count,1260)

    def test_word_layouts_match_original_policy_on_structured_masks(self):
        rng=np.random.default_rng(6347)
        for count,profile in ((5,'adena'),(8,'xp')):
            for _ in range(120):
                mask=np.zeros((12,345),bool)
                cursor=3
                for i in range(count):
                    width=int(rng.integers(2,21))
                    mask[:,cursor:cursor+width]=True
                    cursor+=width+int(rng.integers(1,12))
                expected=[]
                for gap in ((5,) if profile=='xp' else (4,5)):
                    spans=original(mask,gap)
                    if len(spans)==count and all(gap<=b-c<=9 for (_,c),(b,_) in zip(spans,spans[1:])) and spans not in expected:
                        expected.append(spans)
                self.assertEqual(word_layouts(mask,profile),expected)
