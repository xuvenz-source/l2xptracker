"""Keep exact XP numeric segmentation identical to the earlier search."""
import unittest
from functools import lru_cache
import numpy as np
from chat_native import colour_mask,parts,signature
from xp_exact17 import number,digits
from bundle_06347_1328_data import xp_cases
from bundle_06346_1106_data import xp_cases as earlier


def original(body,table):
    if body.ndim!=2 or body.shape[0]!=9 or not 1<=body.shape[1]<=70:return None
    ink=body.any(0);end=len(ink)
    if not ink[0] or not ink[-1]:return None
    ends=np.flatnonzero(ink & ~np.r_[ink[1:],False])+1
    widths={int(shape.split('x')[1]) for shape,_ in table}
    @lru_cache(maxsize=None)
    def paths(start):
        if start==end:return ('',)
        found=set()
        for stop in ends:
            stop=int(stop)
            if stop<=start or stop-start not in widths:continue
            labels=table.get(signature(body[:,start:stop]),())
            if not labels:continue
            nxt=stop
            while nxt<end and not ink[nxt]:nxt+=1
            if stop<end and not 1<=nxt-stop<=4:continue
            for label in labels:
                for tail in paths(nxt):
                    found.add(label+tail)
                    if len(found)>1:return tuple(sorted(found))
        return tuple(sorted(found))
    out=paths(0)
    if len(out)!=1 or not 1<=len(out[0])<=7 or (len(out[0])>1 and out[0][0]=='0'):return None
    return int(out[0])


class ExactNumberConsolidationTests(unittest.TestCase):
    def test_recorded_fields_and_negative_controls_match_original(self):
        checked=0
        for _,row,_ in list(xp_cases())+list(earlier()):
            for t in (235,245):
                mask=colour_mask(row,'xp',t);words=parts(mask,5)
                for i in (3,6):
                    a,b=words[i];body=mask[:,a:b]
                    ys=np.flatnonzero(body.any(1));body=body[ys[0]:ys[-1]+1]
                    self.assertEqual(body.shape[0],9)
                    table=digits(t)
                    for image in (body,body[:,::-1],np.zeros_like(body),np.pad(body,((0,0),(1,1)))):
                        self.assertEqual(number(image,table),original(image,table))
                        checked+=1
        self.assertEqual(checked,256)

    def test_gap_four_and_ambiguity_remain_separate_from_word_search(self):
        body=np.ones((9,2),bool);sig=signature(body)
        pair=np.concatenate((body,np.zeros((9,4),bool),body),axis=1)
        self.assertEqual(number(pair,{sig:{'1'}}),11)
        self.assertIsNone(number(pair,{sig:{'1','2'}}))
        self.assertIsNone(number(pair,{sig:{'0'}}))
        too_wide=np.concatenate((body,np.zeros((9,5),bool),body),axis=1)
        self.assertIsNone(number(too_wide,{sig:{'1'}}))
