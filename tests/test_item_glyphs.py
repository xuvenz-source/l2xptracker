"""Reusable item characters from verified native masks, not generated fonts."""
import unittest
from unittest.mock import patch
import numpy as np
from item_glyphs import decode_word,GLYPHS,glyph_index
from item_words import recognise_item_words,word_library,character_word_pair
from chat_native import parts,signature
from test_item_words import rows,CHAIN

def masks(row):
    r,g,b=row.astype(np.int16).transpose(2,0,1)
    out=[]
    for t in (230,250):
        mask=(g>=t)&(r<90)&(b<90)&(g-r>=120)&(g-b>=120)
        ys=np.flatnonzero(mask.any(1));out.append(mask[ys[0]:ys[-1]+1])
    return out

def glyph(width,bits):
    return np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=9*width).reshape(9,width).astype(bool)

class ItemGlyphTests(unittest.TestCase):
    def test_all_annotated_words_decode_from_characters(self):
        for i,row in rows():
            for t,mask in zip((230,250),masks(row)):
                expected='You have obtained Necklace of Wisdom Chain.'.split()
                with self.subTest(i=i,t=t):
                    self.assertEqual([decode_word(mask[:,a:b],t) for a,b in parts(mask,4)],expected)

    def test_recombined_character_word_pair_not_in_full_word_inventory(self):
        lookup=word_library()
        # Recombine verified variants of o from different words. Both
        # threshold masks must be compatible; no new glyph is invented.
        for i,row in rows():
            low,high=masks(row)
            a,b=parts(low,4)[0];c,d=parts(high,4)[0]
            w1,w2=low[:,a:b].copy(),high[:,c:d].copy()
            for width,bits in GLYPHS[230]['o']:
                for width2,bits2 in GLYPHS[250]['o']:
                    if width!=6 or width2!=6:continue
                    g1,g2=glyph(width,bits),glyph(width2,bits2)
                    if np.any(g2&~g1):continue
                    w1[:,8:14]=g1;w2[:,8:14]=g2
                    if (signature(w1),signature(w2)) in lookup:continue
                    self.assertEqual(character_word_pair(w1,w2,lookup),'You')
                    # Substitute into an otherwise native row. Recompose
                    # the threshold masks rather than scaling the image.
                    changed=row.copy()
                    ys=np.flatnonzero((row[:,:,1]>=230).any(1))
                    # Synthetic fixtures have green glyph pixels only.
                    changed[ys[0]:ys[-1]+1,a:b]=0
                    changed[ys[0]:ys[-1]+1,a:b][w1]=(0,230,0)
                    changed[ys[0]:ys[-1]+1,c:d][w2]=(0,250,0)
                    self.assertEqual(recognise_item_words(changed),CHAIN)
                    return
        self.fail('No novel compatible recombination')

    def test_ambiguous_groups_and_missing_ink_abstain(self):
        _,row=next(rows());low,high=masks(row)
        a,b=parts(low,4)[0];c,d=parts(high,4)[0]
        word=low[:,a:b].copy();other=high[:,c:d]
        index={w:{bits:set(labels) for bits,labels in shapes.items()} for w,shapes in glyph_index(230).items()}
        for shapes in index.values():
            for labels in shapes.values():
                if 'Y' in labels:labels.add('X')
        with patch('item_glyphs.glyph_index',return_value=index):
            self.assertIsNone(decode_word(word,230))
        self.assertIsNone(decode_word(word[:,:-1],230))
        damaged=word.copy();damaged[:,8:14]=False
        self.assertIsNone(character_word_pair(damaged,other,word_library()))
        # The exact single-threshold word library must not contradict a
        # character decode, even where the complete pair is unseen.
        lookup=dict(word_library());lookup[(signature(word),('9x1',1))]={'Other'}
        self.assertIsNone(character_word_pair(word,other,lookup))
