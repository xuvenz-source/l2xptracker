import unittest
from unittest.mock import patch
import numpy as np
from target_glyphs import TargetGlyphProfile,prepared_name

# Synthetic test fixtures only; never added to a production corpus.
A=np.array([[1,1,1],[1,0,1],[1,0,1],[1,1,1],[1,0,1],
            [1,0,1],[1,0,1],[1,0,1],[1,0,1]],bool)
B=np.array([[1,1,0],[1,0,1],[1,0,1],[1,1,0],[1,0,1],
            [1,0,1],[1,0,1],[1,0,1],[1,1,0]],bool)

def image(*parts):
    mask=np.concatenate(parts,axis=1)
    rgb=np.zeros((13,mask.shape[1]+6,3),np.uint8)
    rgb[2:11,3:3+mask.shape[1]]=mask[:,:,None]*255
    return rgb

def gap(n):return np.zeros((9,n),bool)


class TargetGlyphTests(unittest.TestCase):
    def test_independent_groups_recombine_without_dictionary(self):
        p=TargetGlyphProfile()
        self.assertTrue(p.learn(image(A,gap(1),B),'AB',[('A',0,3),('B',4,7)]))
        self.assertEqual(p.read(image(B,gap(2),A)),'BA')
        self.assertEqual(p.read(image(B,gap(5),A)),'B A')
        self.assertEqual(p.summary(),dict(shapes=4,conflicts=0,saturated=False))

    def test_conflicting_label_rejects_even_known_word(self):
        p=TargetGlyphProfile()
        p.learn(image(A,gap(1),B),'AB',[('A',0,3),('B',4,7)])
        p.learn(image(A,gap(1),B),'CB',[('C',0,3),('B',4,7)])
        self.assertIsNone(p.read(image(A,gap(1),B)))
        self.assertEqual(p.summary()['conflicts'],2)

    def test_no_implicit_chat_corpus_or_unseen_pixel_repair(self):
        p=TargetGlyphProfile()
        self.assertIsNone(p.read(image(A,gap(1),B)))
        p.learn(image(A,gap(1),B),'AB',[('A',0,3),('B',4,7)])
        changed=image(A,gap(1),B);changed[5,4]=180
        self.assertIsNone(p.read(changed))
        self.assertIsNone(p.read(image(A,gap(10),B)))

    def test_bad_training_example_is_atomic(self):
        p=TargetGlyphProfile()
        for label,groups in [('AB',[('A',0,2),('B',4,7)]),
                             ('BA',[('A',0,3),('B',4,7)]),
                             ('AB',[('A',0,3)]),
                             ('AB',[('A',0,3),('B',3,7)])]:
            with self.subTest(groups=groups),self.assertRaises(ValueError):
                p.learn(image(A,gap(1),B),label,groups)
        self.assertEqual(p.shapes,0)

    def test_joined_and_split_paths_conflict_even_same_spelling(self):
        p=TargetGlyphProfile();rgb=image(A,gap(1),B)
        p.learn(rgb,'AB',[('A',0,3),('B',4,7)])
        p.learn(rgb,'AB',[('AB',0,7)])
        self.assertEqual(p.read_details(rgb),(None,'ambiguous_segmentation'))

    def test_saturation_and_unsupported_geometry_fail_closed(self):
        p=TargetGlyphProfile()
        with patch('target_glyphs.MAX_SHAPES',2):
            self.assertFalse(p.learn(image(A,gap(1),B),'AB',[('A',0,3),('B',4,7)]))
        self.assertIsNone(p.read(image(A,gap(1),B)))
        self.assertIsNone(prepared_name(np.zeros((13,30,3),np.uint8)))

    def test_replay_identity_matches_exact_decoder_cache_key(self):
        from target_glyphs import prepared_key
        from target_glyph_replay import paired_ink_identity
        rgb=image(A,gap(1),B)
        p=TargetGlyphProfile()
        p.learn(rgb,'AB',[('A',0,3),('B',4,7)])
        self.assertEqual(p.read(rgb),'AB')
        key=next(iter(p.cache))
        self.assertEqual(paired_ink_identity(rgb),key)
        shifted=np.pad(rgb,((1,0),(0,1),(0,0)))
        self.assertEqual(paired_ink_identity(shifted),key)
        changed=rgb.copy();changed[5,4]=180
        self.assertNotEqual(paired_ink_identity(changed),key)
        one=np.ones((9,8),bool);two=np.ones((12,6),bool)
        self.assertEqual(prepared_key(one,one)[1:],prepared_key(two,two)[1:])
        self.assertNotEqual(prepared_key(one,one),prepared_key(two,two))
        self.assertEqual(prepared_key(one,one),prepared_key(one,one.copy()))

    def test_exact_cache_reuses_only_masks_and_invalidates_conflicts(self):
        p=TargetGlyphProfile();rgb=image(A,gap(1),B)
        p.learn(rgb,'AB',[('A',0,3),('B',4,7)])
        with patch.object(p,'_decode',wraps=p._decode) as decode:
            self.assertEqual(p.read(rgb),'AB')
            shifted=np.pad(rgb,((1,0),(0,1),(0,0)))
            self.assertEqual(p.read(shifted),'AB')
            decode.assert_called_once()
            self.assertEqual(p.cache_summary()['hits'],1)
            p.learn(rgb,'CB',[('C',0,3),('B',4,7)])
            self.assertEqual(p.cache_summary()['entries'],0)
            self.assertIsNone(p.read(rgb))
            self.assertEqual(decode.call_count,2)

    def test_negative_cache_bounded_and_cleared_after_learning(self):
        p=TargetGlyphProfile()
        with patch('target_glyphs.CACHE_LIMIT',2):
            for n in (1,2,3):self.assertIsNone(p.read(image(A,gap(n),B)))
            self.assertEqual(p.cache_summary()['entries'],2)
        p.learn(image(A,gap(1),B),'AB',[('A',0,3),('B',4,7)])
        self.assertEqual(p.cache_summary()['entries'],0)
        self.assertEqual(p.read(image(A,gap(3),B)),'AB')

    def test_label_binding_budget_bounds_conflicts_and_invalidates_cached_results(self):
        p=TargetGlyphProfile();rgb=image(A,gap(1),B)
        with patch('target_glyphs.MAX_LABEL_BINDINGS',6):
            self.assertTrue(p.learn(rgb,'AB',[('A',0,3),('B',4,7)]))
            self.assertTrue(p.learn(rgb,'AB',[('A',0,3),('B',4,7)]))
            self.assertEqual(p.label_bindings,4)
            self.assertEqual(p.read(rgb),'AB')
            self.assertTrue(p.learn(rgb,'CB',[('C',0,3),('B',4,7)]))
            self.assertEqual(p.shapes,4)
            self.assertEqual(p.label_bindings,6)
            self.assertIsNone(p.read(rgb))
            self.assertFalse(p.learn(rgb,'DB',[('D',0,3),('B',4,7)]))
            self.assertEqual(p.label_bindings,6)
            self.assertEqual(p.shapes,4)
            self.assertEqual(p.cache_summary()['entries'],0)
            self.assertEqual(p.read_details(rgb),(None,'profile_saturated'))
            self.assertFalse(p.learn(rgb,'AB',[('A',0,3),('B',4,7)]))

    def test_repeated_group_within_training_example_counts_unique_bindings(self):
        p=TargetGlyphProfile()
        with patch('target_glyphs.MAX_LABEL_BINDINGS',2):
            self.assertTrue(p.learn(image(A,gap(1),A),'AA',[('A',0,3),('A',4,7)]))
            self.assertEqual(p.label_bindings,2)
            self.assertEqual(p.shapes,2)
            self.assertEqual(p.read(image(A,gap(1),A)),'AA')
