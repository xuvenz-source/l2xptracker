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
        self.assertEqual(set(data), {"adena", "xp", "item", "consumable", "other"})
        labels = {label for profile in data.values()
                  for threshold in profile.values() for label in threshold}
        self.assertTrue(set("0123456789") <= labels)
        self.assertEqual(sum(len(s) == 1 and s.isalpha() for s in labels), 39)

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

    def test_abstains_on_unsupported_or_disagreeing_masks(self):
        self.assertIsNone(decode_word(np.zeros((8, 10), dtype=bool)))
        self.assertIsNone(decode_word(np.zeros((9, 10), dtype=bool)))
        self.assertIsNone(decode_word_pair(
            mask(FIXTURES[0][4], 12, 20), mask(FIXTURES[2][5], 9, 14)))


if __name__ == "__main__":
    unittest.main()
