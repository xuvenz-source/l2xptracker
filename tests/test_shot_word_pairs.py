"""Exact paired Soulshot wording: independently verified words, exact grade."""
import unittest
import numpy as np
from chat_native import SHOT_WORD_PAIRS,PATTERNS,recognise_shot_words,recognise_small_shot
from test_small_word_glyphs_06312 import rows

def composed(pitch=18):
    row=np.zeros((pitch,349,3),np.uint8);x=24
    for i,label in enumerate(PATTERNS['shot']):
        pair=SHOT_WORD_PAIRS[label][-1 if i%2 else 0]
        for value,level in zip(pair,(230,255)):
            shape,bits=value.split(':');h,w=map(int,shape.split('x'))
            m=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[3:3+h,x:x+w][m]=(0,170,level)
        x+=w+5
    return row

class ShotWordsTests(unittest.TestCase):
    def test_native_and_recombined_exact_words(self):
        for _,kind,row in rows():
            if kind=='shot':self.assertTrue(recognise_shot_words(row))
        for pitch in (16,18):
            self.assertTrue(recognise_shot_words(composed(pitch)))
            self.assertTrue(recognise_small_shot(composed(pitch)))
    def test_grade_is_never_approximated(self):
        row=composed();row[:,103:117]=0
        self.assertFalse(recognise_shot_words(row))
        self.assertFalse(recognise_small_shot(row))
        self.assertFalse(recognise_shot_words(composed()[:,26:]))
        self.assertFalse(recognise_shot_words(composed()[:,:,[2,0,1]]))
