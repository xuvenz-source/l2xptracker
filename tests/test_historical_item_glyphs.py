"""Historical item word replay. Native masks only; no recipient or background."""
import unittest
import numpy as np
from item_glyphs import decode_word, decode_word_pair, glyph_index, descender_index
from item_words import character_word_pair, word_library

# 0.63.3 rows 01/04, 0.63.13 row 16, 0.63.15 row 13, 0.63.16 row 14.
CASES = [
    ("Charcoal.", 12, 50, "388000000002102000000000880b0e28c30e22022048002048808812208412202224882124880891220851210224480024493888d20c30d240000000000000000000000000000000000000", "388000000002102000000000880b0e28c30e22022048000048808812208412202224882124880891220851210224480004493888d20c30d240000000000000000000000000000000000000"),
    ("Healing", 12, 40, "840002400084000200008430e24b0f8408124891fc8812489184f8924891848112489184011248918438d2488d00000000010000000000000000000e", "840002400084000200008430e24b078408124881fc8012489184f8924891848112489184011248918430d2488d00000000010000000000000000000c"),
    ("Potion.", 12, 35, "e00440001000800002233d0c58441220488821448511c42890a220851214440122048980c343112000000000000000000000000000", "e00440001000800002233d0c58440220088821448511c42890a220851214440022008980c343112000000000000000000000000000"),
    ("Thread.", 9, 41, "fe800000040840000002042c51870f02112020488108911024408448f89220422440891021122044891089071a3480", "fe800000040840000002042c51870f02112020408108910024408448f89220422440891021120044891089061a3480"),
    ("Thread.", 9, 41, "fe800000040840000002042c51870f02112020408108911024408448f89220422440891021120044891089071a3480", "fe800000040840000002042c51870702112020408108910024408448f89220422440891021120044891089061a3480"),
    ("Suede.", 9, 36, "7800004008000004008110c3c308110244083912244880d13e44f805120448001120440170d0e34390", "3800004008000004008110c3c308110204083112044800513e44f805120448001100440170d0c34310"),
]

def mask(h,w,bits):
    return np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8),
                         count=h*w).reshape(h,w).astype(bool)

class HistoricalItemGlyphTests(unittest.TestCase):
    def test_native_words_at_both_thresholds(self):
        for label,h,w,lo,hi in CASES:
            with self.subTest(label=label,lo=lo):
                low,high=mask(h,w,lo),mask(h,w,hi)
                self.assertEqual(decode_word(low,230),label)
                self.assertEqual(decode_word(high,250),label)
                self.assertEqual(decode_word_pair(low,high),label)

    def test_candidate_does_not_authorize_unknown_loot(self):
        for label,h,w,lo,hi in CASES:
            self.assertIsNone(character_word_pair(mask(h,w,lo),mask(h,w,hi),word_library()))

    def test_no_conflicting_labels(self):
        for threshold in (230,250):
            for index in (glyph_index(threshold),descender_index(threshold)):
                for shapes in index.values():
                    self.assertTrue(all(len(labels)==1 for labels in shapes.values()))
