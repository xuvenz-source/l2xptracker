"""Profile-paired glyph segmentation and non-authorizing loot shadow."""
import unittest
from unittest.mock import patch
import numpy as np

from chat_style import CUSTOM_COLOURS
from paired_glyphs import paired_word,profile_index,_paired_packed
from shared_item import item_candidate,strict_item_candidate
from tracker import configured_ocr_rows
from performance_stats import PerformanceStats
from test_yellow_loot_06321 import rows


class ProfilePairedTests(unittest.TestCase):
    def setUp(self):
        _paired_packed.cache_clear()
        self.addCleanup(_paired_packed.cache_clear)

    def test_verified_same_profile_letter_and_wrong_profile(self):
        # Exact yellow W, extracted from a native 0.63.21 row.
        def mask(bits):
            return np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),
                                 count=90).reshape(9,10).astype(bool)
        low=mask('845114a5294a08a308c63180')
        high=mask('84111485294a08a308c63100')
        self.assertEqual(paired_word(low,high,'adena'),'W')
        self.assertIsNone(paired_word(low,high,'unknown'))
        damaged=high.copy();damaged[~low]=True
        self.assertIsNone(paired_word(low,damaged,'adena'))
        self.assertIsNone(paired_word(low[:8],high[:8],'adena'))
        self.assertIsNone(paired_word(low[:,1:],high,'adena'))

    def test_reject_competing_labels_and_segmentation(self):
        one=np.ones((9,1),bool)
        word=np.concatenate((one,np.zeros((9,1),bool),one),axis=1)
        a=np.packbits(one).tobytes();both=np.packbits(word).tobytes()
        good={1:{a:{'l'}}}
        with patch('paired_glyphs.profile_index',return_value=good):
            self.assertEqual(paired_word(word,word,'item'),'ll')
        ambiguous={1:{a:{'l'}},3:{both:{'ll'}}}
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',return_value=ambiguous):
            self.assertIsNone(paired_word(word,word,'item'))
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=[good,{1:{a:{'l','I'}}}]):
            self.assertIsNone(paired_word(word,word,'item'))
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=[good,{1:{a:{'I'}}}]):
            self.assertIsNone(paired_word(word,word,'item'))

    def test_real_native_candidate_and_strict_geometry(self):
        name,row=list(rows())[1]
        candidate=item_candidate(row,'adena')
        line='You have earned '+name+'.'
        self.assertEqual(strict_item_candidate(row,'adena',candidate),line)
        self.assertIsNone(strict_item_candidate(row[:,30:],'adena',candidate))
        damaged=row.copy();damaged[0,100]=(255,255,0)
        self.assertIsNone(strict_item_candidate(damaged,'adena',candidate))
        self.assertIsNone(strict_item_candidate(row,'item',candidate))
        self.assertIsNone(strict_item_candidate(row,'adena',('You have earned 2 Wolf Pelt.',('explicit',('You','Wolf Pelt',2)))))
        self.assertIsNone(strict_item_candidate(row,'adena',('Other has earned Wolf Pelt.',('implicit',('Other','Wolf Pelt',1)))))
        self.assertIsNone(strict_item_candidate(row,'adena',('You have earned Wolf Belt.',('implicit',('You','Wolf Belt',1)))))

    def test_shadow_preserves_ocr_and_review_outcomes(self):
        name,row=list(rows())[1]
        line='You have earned '+name+'.'
        for text,outcome in ((line,'agree'),('You have earned 2 Wolf Pelt.','review'),('Other has earned Wolf Pelt.','review')):
            stats=PerformanceStats()
            with patch('tracker.performance',stats),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=text) as ocr,patch('experimental_tahoma.count') as count:
                out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertGreaterEqual(ocr.call_count,2)
            self.assertEqual(len(out),1)
            if outcome=='agree':self.assertEqual(out,[('line',line)])
            else:self.assertTrue(out[0][0].startswith('uncertain'))
            count.assert_any_call('shared_item_strict_candidate')
            count.assert_any_call('shared_item_strict_'+outcome)
            self.assertEqual(stats.report()['operations']['recognition_shared_item_strict']['calls'],1)

    def test_shadow_failure_does_not_change_reward(self):
        name,row=list(rows())[1];line='You have earned '+name+'.'
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line),patch('shared_item.strict_item_candidate',side_effect=RuntimeError('test')),patch('experimental_tahoma.count') as count:
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])
        count.assert_any_call('shared_item_strict_error')

    def test_ambiguous_joined_alternative_cannot_be_discarded(self):
        one=np.ones((9,1),bool)
        word=np.concatenate((one,np.zeros((9,1),bool),one),axis=1)
        a=np.packbits(one).tobytes();both=np.packbits(word).tobytes()
        low={1:{a:{'l'}},3:{both:{'ll','U'}}}
        high={1:{a:{'l'}},3:{both:{'ll'}}}
        with patch('paired_glyphs.profile_index',side_effect=[low,high]):
            self.assertIsNone(paired_word(word,word,'item'))

    def test_cache_is_exact_bounded_and_profile_isolated(self):
        low=np.unpackbits(np.frombuffer(bytes.fromhex('845114a5294a08a308c63180'),np.uint8),count=90).reshape(9,10).astype(bool)
        high=np.unpackbits(np.frombuffer(bytes.fromhex('84111485294a08a308c63100'),np.uint8),count=90).reshape(9,10).astype(bool)
        self.assertEqual(paired_word(low,high,'adena'),'W')
        first=_paired_packed.cache_info()
        self.assertEqual(first.misses,1)
        self.assertEqual(paired_word(low.copy(),high.copy(),'adena'),'W')
        self.assertEqual(_paired_packed.cache_info().hits,first.hits+1)
        paired_word(low,high,'item')
        self.assertEqual(_paired_packed.cache_info().misses,2)
        modified=high.copy()
        modified[tuple(np.argwhere(high)[0])]=False
        paired_word(low,modified,'adena')
        self.assertEqual(_paired_packed.cache_info().misses,3)
        self.assertEqual(paired_word(low,high,'adena'),'W')
        blank=np.zeros((9,10),bool)
        self.assertIsNone(paired_word(blank,blank,'adena'))
        self.assertIsNone(paired_word(blank,blank,'adena'))
        self.assertEqual(_paired_packed.cache_info().misses,4)
        self.assertEqual(_paired_packed.cache_info().maxsize,2048)

    def test_identical_masks_reuse_packing_but_keep_threshold_authority(self):
        from paired_glyphs import paired_word_details
        one=np.ones((9,1),bool)
        word=np.concatenate((one,np.zeros((9,2),bool),one),axis=1)
        bits=np.packbits(one).tobytes()
        index={1:{bits:{'l'}}}
        with patch('paired_glyphs.profile_index',return_value=index),patch('paired_glyphs.np.unpackbits',wraps=np.unpackbits) as unpack,patch('paired_glyphs.np.packbits',wraps=np.packbits) as pack:
            self.assertEqual(paired_word_details(word,word,'item'),('ll','verified'))
            self.assertEqual(unpack.call_count,1)
            self.assertEqual(pack.call_count,3) # one shared input key, two glyphs
        _paired_packed.cache_clear()
        with patch('paired_glyphs.profile_index',side_effect=[index,{1:{bits:{'I'}}}]):
            self.assertEqual(paired_word_details(word,word,'item'),(None,'no_common_segmentation'))

    def test_partial_pattern_reuses_geometry_and_preserves_directional_results(self):
        from paired_glyphs import partial_word_pattern,partial_word_prefix,partial_word_suffix
        one=np.ones((9,1),bool)
        gap=np.zeros((9,2),bool)
        unknown=np.zeros((9,2),bool);unknown[4,:]=True
        word=np.concatenate((one,gap,one,gap,unknown,gap,one,gap,one),axis=1)
        index={1:{np.packbits(one).tobytes():{'l'}}}
        with patch('paired_glyphs.profile_index',return_value=index) as lookup:
            self.assertEqual(partial_word_prefix(word,word,'item'),'ll')
            self.assertEqual(partial_word_suffix(word,word,'item'),'ll')
            self.assertEqual(lookup.call_count,4)
            lookup.reset_mock()
            self.assertEqual(partial_word_pattern(word,word,'item'),'ll?ll')
            self.assertEqual(lookup.call_count,2)
            lookup.reset_mock()
            self.assertIsNone(partial_word_pattern(word[:8],word[:8],'item'))
            lookup.assert_not_called()

    def test_common_label_matches_previous_intersection_for_every_small_label_set(self):
        from itertools import combinations
        from paired_glyphs import common_label
        labels=('A','B','AB','1')
        sets=[set(v) for n in range(len(labels)+1) for v in combinations(labels,n)]
        for one in sets:
            for two in sets:
                common=one & two
                expected=(min(common),len(one)!=1 or one!=two) if common else None
                self.assertEqual(common_label(one,two),expected)

    def test_singleton_glyph_match_avoids_set_intersection_without_weakening_conflicts(self):
        from paired_glyphs import common_label
        class NoIntersection(set):
            def __and__(self,other):raise AssertionError('unnecessary intersection')
        self.assertEqual(common_label(NoIntersection({'A'}),{'A'}),('A',False))
        self.assertEqual(common_label(NoIntersection({'A'}),{'A','B'}),('A',True))
        self.assertEqual(common_label(NoIntersection({'A','B'}),{'B'}),('B',True))
        self.assertIsNone(common_label(NoIntersection({'A'}),{'B'}))
