"""Cross-colour replay using native, independently isolated word masks."""
import unittest

import numpy as np

from chat_glyphs import decode_word, decode_word_pair, glyph_index, inventory


FIXTURES = (
    ("xp", "You", 12, 20,
     "80000440000831128091108511085110851100911030d000000000000000",
     "80000440000031128091108511085110851100911030d000000000000000"),
    ("adena", "have", 9, 25,
     "8000004000002c3909d102499883248c4c927e24462112231888d18780",
     "8000004000002c3909d102491881248c4c927e24462112231088d18780"),
    ("consumable", "No", 9, 14,
     "c4031008432902848652184863028430",
     "84031008432900848652184863008430"),
    ("item", "You", 9, 20,
     "80000440000831128091108511085110851100911030d0",
     "80000440000031128011108511085110851100111030d0"),
)


def mask(bits, height, width):
    return np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8),
                         count=height*width).reshape(height, width).astype(bool)


class SharedChatGlyphsTests(unittest.TestCase):
    def test_inventory_coverage(self):
        data = inventory()
        self.assertEqual(set(data), {"adena", "xp", "item", "consumable", "other", "white"})
        labels = {label for profile in data.values()
                  for threshold in profile.values() for label in threshold}
        self.assertTrue(set("0123456789") <= labels)
        self.assertTrue(set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz") <= labels)
        self.assertEqual(sum(len(s) == 1 and s.isalpha() for s in labels), 52)

    def test_no_label_collisions_at_either_height(self):
        for height in (9, 12):
            for shapes in glyph_index(height).values():
                self.assertTrue(all(len(labels) == 1 for labels in shapes.values()))

    def test_native_words_and_held_out_colour(self):
        for profile, text, h, w, low, high in FIXTURES:
            with self.subTest(profile=profile):
                a, b = mask(low, h, w), mask(high, h, w)
                self.assertEqual(decode_word_pair(a, b), text)
                self.assertEqual(decode_word_pair(a, b, exclude_profile=profile), text)

    def test_white_calibration_missing_letters(self):
        # Native PNG row 107:119, columns 59:148, isolated at 110/130.
        low = mask("f9c723418c3c1e20bf100040409320c6231198c1800020204b107730d864408d9bf01027082a9028122082483f88138417481409b0c1183404096209240a0450408c1202049104930d862840461901064c82088c471c602498f9ce237d043c1f043f166f80000000000003000008000000000000000180000c000000000000000070000c0000", 12, 89)
        high = mask("f9c723418c3c1e20bf100040409320c621109841800020204b106720d064408d9bf01025082a9028122082483f8813841748140990c1181404096209240a0450408c1202049104120d0628404611010244820884431c602498f9ce237d043c1f043f166f800000000000030000080000000000000001800004000000000000000070000c0000", 12, 89)
        self.assertTrue(np.all(~high | low))
        self.assertEqual(decode_word(low), "EIJKLMOQVZjxz")
        self.assertEqual(decode_word(high), "EIJKLMOQVZjxz")
        self.assertEqual(decode_word_pair(low, high), "EIJKLMOQVZjxz")
        self.assertIsNone(decode_word_pair(low, high, exclude_profile="white"))
        self.assertIsNone(decode_word_pair(low[:, 1:], high[:, 1:]))

    def test_native_white_punctuation_and_quote_ambiguity(self):
        # Native PNG row 8:20, columns 56:181. Both complete masks are
        # ambiguous because a double quote is also two apostrophes.
        low = mask("00009c0000848739c4128e07c050400000043000044620492094986304860000222084006611024a04a446fcfe7c0001110c200220c812d0253c2ca14287f00008c1001102409d3001e9450a1c000000447f388812040a4009ca281078000002204008409020d200465b4fc14ff01100020042048104b003337c280a00988888100210640867000ecc0141e0008040000030c220400000003e000200040600000102310200000000000010006020000008090e700000000000008000", 12, 125)
        high = mask("00009c0000848738c4128e07c050400000043000044620492094886304820000222084006211024a04a446f87e7c0001110c200220c81250253428a14287f00008c1001102408d3000e9450a1c000000447f388812040a4009ca2810700000022040084090209200465b4fc14ff010000200420481049003336c200a00988888100210640823000e4c0141e00080400000204220400000001e000200040400000102310200000000000010002020000000090e700000000000008000", 12, 125)
        self.assertTrue(np.all(~high | low))
        self.assertEqual(decode_word_pair(low[:, :76], high[:, :76]), ".,:;!?+-/()[]%'")
        self.assertEqual(decode_word_pair(low[:, 83:], high[:, 83:]), "&@#$=")
        self.assertIsNone(decode_word_pair(low[:, 78:81], high[:, 78:81]))
        self.assertIsNone(decode_word_pair(low, high))
        labels = {label for profile in inventory().values()
                  for threshold in profile.values() for label in threshold}
        self.assertTrue(set(".,:;!?+-/()[]%'\"&@#$=") <= labels)

    def test_packed_cache_reuses_exact_masks_and_isolates_profiles(self):
        from chat_glyphs import _decode_packed
        _decode_packed.cache_clear()
        try:
            profile, label, h, w, lo, hi = FIXTURES[0]
            low = mask(lo, h, w)
            self.assertEqual(decode_word(low), label)
            first = _decode_packed.cache_info()
            self.assertEqual(first.misses, 1)
            self.assertEqual(decode_word(low.copy()), label)
            self.assertEqual(_decode_packed.cache_info().hits, first.hits+1)
            decode_word(low, exclude_profile=profile)
            self.assertEqual(_decode_packed.cache_info().misses, first.misses+1)
            damaged = low.copy()
            damaged[:, 0] = False
            self.assertIsNone(decode_word(damaged))
            self.assertIsNone(decode_word(damaged.copy()))
            self.assertEqual(_decode_packed.cache_info().maxsize, 2048)
            self.assertEqual(decode_word(low), label)
        finally:
            _decode_packed.cache_clear()

    def test_abstains_on_unsupported_or_disagreeing_masks(self):
        self.assertIsNone(decode_word(np.zeros((8, 10), dtype=bool)))
        self.assertIsNone(decode_word(np.zeros((9, 10), dtype=bool)))
        self.assertIsNone(decode_word_pair(
            mask(FIXTURES[0][4], 12, 20), mask(FIXTURES[2][5], 9, 14)))


if __name__ == "__main__":
    unittest.main()
