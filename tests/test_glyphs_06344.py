"""Verified reusable characters from the 0.63.44 live bundle."""
import unittest
import numpy as np
from chat_glyph_data import GLYPHS_06344,GLYPHS_06344_EXTENDED
from chat_glyphs import inventory,decode_word_pair,inventory_summary
from paired_glyphs import paired_word,profile_index

def mask(h,w,bits):
    return np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)

class LiveGlyph06344Tests(unittest.TestCase):
    def test_new_observations_have_exact_provenance_and_nested_masks(self):
        thresholds={'item':(230,250),'consumable':(230,250),'xp':(235,245),'adena':(180,195)}
        for row,profile,label,h,w,lo,hi in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED):
            with self.subTest(row=row,label=label):
                a,b=mask(h,w,lo),mask(h,w,hi)
                self.assertTrue(a[:,0].any() and a[:,-1].any() and b[:,0].any() and b[:,-1].any())
                self.assertFalse(np.any(b & ~a))
                for threshold,bits in zip(thresholds[profile],(lo,hi)):
                    self.assertIn([h,w,bits],inventory()[profile][str(threshold)][label])
                    self.assertIn(label,profile_index(profile,threshold,h)[w][bytes.fromhex(bits)])
        report=inventory_summary()
        for profile,labels in (('xp','6'),('item','GE'),('consumable','AD')):
            for label in labels:self.assertNotIn(label,report['profiles'][profile]['missing_common'])
        self.assertEqual(report['conflicting_shapes'],0)

    def test_recombine_new_profile_glyphs_without_word_templates(self):
        entries={(profile,label):(mask(h,w,lo),mask(h,w,hi)) for _,profile,label,h,w,lo,hi in GLYPHS_06344}
        for profile,word in (('item','GE'),('consumable','DA'),('adena','1847')):
            with self.subTest(profile=profile,word=word):
                low=[];high=[]
                for label in word:
                    if low:
                        low.append(np.zeros((9,3),bool));high.append(np.zeros((9,3),bool))
                    a,b=entries[profile,label];low.append(a);high.append(b)
                a=np.concatenate(low,axis=1);b=np.concatenate(high,axis=1)
                self.assertEqual(paired_word(a,b,profile),word)
                self.assertIsNone(paired_word(a[:,1:],b,profile))
                changed=b.copy();changed[~a]=True
                self.assertIsNone(paired_word(a,changed,profile))
        a,b=entries['xp','6']
        self.assertEqual(decode_word_pair(a,b),'6')

    def test_extended_corpus_recombines_all_yellow_digits_and_blue_words(self):
        entries={}
        for _,profile,label,h,w,lo,hi in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED):
            entries.setdefault((profile,label),(mask(h,w,lo),mask(h,w,hi)))
        # Use observed joined ot instead of splitting its touching letters.
        for profile,labels in (('adena',tuple('9081726354')),('consumable',('A','n','t','i','d','ot','e','.')),('item',tuple('Diamond'))):
            with self.subTest(profile=profile,labels=labels):
                low=[];high=[]
                for label in labels:
                    if low:
                        low.append(np.zeros((9,3),bool));high.append(np.zeros((9,3),bool))
                    a,b=entries[profile,label];low.append(a);high.append(b)
                a=np.concatenate(low,axis=1);b=np.concatenate(high,axis=1)
                self.assertEqual(paired_word(a,b,profile),''.join(labels))
                self.assertIsNone(paired_word(np.pad(a,((0,0),(1,0))),np.pad(b,((0,0),(1,0))),profile))
