"""Native recipe glyphs and vocabulary-independent recombination tests."""
import unittest
import numpy as np

from chat_native import parts
from item_glyphs import (GLYPHS, DESCENDER_GLYPHS, decode_word,
                         decode_word_pair, glyph_index, descender_index)
from item_words import character_word_pair, word_library
from test_final_evidence_06317 import rows


def recipe_masks():
    row = dict(rows())[4].astype(np.int16)
    r, g, b = row.transpose(2, 0, 1)
    out = []
    for t in (230, 250):
        m = (g >= t) & (r < 90) & (b < 90) & (g-r >= 120) & (g-b >= 120)
        ys = np.flatnonzero(m.any(1))
        out.append(m[ys[0]:ys[-1]+1])
    return out


def compose(word, threshold):
    """Recombine only exact observed glyphs, with two blank columns."""
    groups = []
    for label in word:
        desc = label in DESCENDER_GLYPHS[threshold]
        width, bits = (DESCENDER_GLYPHS if desc else GLYPHS)[threshold][label][0]
        height = 12 if desc else 9
        mask = np.unpackbits(np.frombuffer(bytes.fromhex(bits), np.uint8),
                             count=height*width).reshape(height, width).astype(bool)
        if not desc:
            mask = np.pad(mask, ((0, 3), (0, 0)))
        if groups:
            groups.append(np.zeros((12, 2), bool))
        groups.append(mask)
    return np.concatenate(groups, axis=1)


class RecipeGlyphTests(unittest.TestCase):
    def test_native_recipe_every_word_without_word_library(self):
        low, high = recipe_masks()
        expected = 'You have obtained Recipe: Blue Diamond Necklace.'.split()
        for t, m in ((230, low), (250, high)):
            self.assertEqual(m.shape[0], 12)
            self.assertEqual([decode_word(m[:, a:b], t) for a, b in parts(m, 4)], expected)
        for label, (a, b), (c, d) in zip(expected, parts(low, 4), parts(high, 4)):
            self.assertEqual(decode_word_pair(low[:, a:b], high[:, c:d]), label)

    def test_new_words_without_catalogue_and_safe_runtime_gate(self):
        for word in ('Blade', 'Damp'):
            low, high = (compose(word, t) for t in (230, 250))
            self.assertFalse(np.any(high & ~low))
            self.assertEqual(decode_word_pair(low, high), word)
            # A candidate is not permission to book an unknown reward.
            self.assertIsNone(character_word_pair(low, high, word_library()))
            self.assertIsNone(decode_word_pair(low[:, :-1], high[:, :-1]))
        self.assertIsNone(decode_word_pair(compose('Blade', 230), compose('Damp', 250)))

    def test_no_new_label_collisions_and_baseline_preserved(self):
        for t in (230, 250):
            for index in (glyph_index(t), descender_index(t)):
                self.assertTrue(all(len(labels) == 1 for shapes in index.values()
                                    for labels in shapes.values()))
        self.assertEqual(decode_word(compose('Blade', 230)[:9], 230), 'Blade')
        # Unsupported height and lost descender cannot become a verified p.
        self.assertIsNone(decode_word(compose('Damp', 230)[:11], 230))
        self.assertIsNone(decode_word(compose('Damp', 230)[:9], 230))
