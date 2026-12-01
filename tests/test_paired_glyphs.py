"""Profile-paired glyph segmentation and non-authorizing loot shadow."""
import unittest
from unittest.mock import patch
import numpy as np

from chat_style import CUSTOM_COLOURS
from paired_glyphs import paired_word,profile_index
from shared_item import item_candidate,strict_item_candidate
from tracker import configured_ocr_rows
from performance_stats import PerformanceStats
from test_yellow_loot_06321 import rows


class ProfilePairedTests(unittest.TestCase):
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
        with patch('paired_glyphs.profile_index',return_value=ambiguous):
            self.assertIsNone(paired_word(word,word,'item'))
        with patch('paired_glyphs.profile_index',side_effect=[good,{1:{a:{'l','I'}}}]):
            self.assertIsNone(paired_word(word,word,'item'))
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
