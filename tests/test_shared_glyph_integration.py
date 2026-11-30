"""Integration safeguards for shared glyph candidates."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_native import signature
from chat_glyphs import reward_candidate, decode_word_pair
from item_words import character_word_pair
from test_chat_glyphs import FIXTURES, mask
from test_final_evidence_06317 import rows, AMOUNTS


class SharedGlyphIntegrationTests(unittest.TestCase):
    def test_known_word_fallback_from_other_colour(self):
        _,label,h,w,lo,hi=FIXTURES[0]
        low,high=mask(lo,h,w),mask(hi,h,w)
        self.assertEqual(decode_word_pair(low,high,exclude_profile='xp'),label)
        lookup={(('9x1',1),('9x1',2)):frozenset([label])}
        with patch('item_glyphs.candidate_spellings',return_value=()):
            self.assertIsNone(character_word_pair(low,high,lookup))
            self.assertEqual(character_word_pair(low,high,lookup,allow_shared=True),label)
            self.assertIsNone(character_word_pair(low,high,{},allow_shared=True))
            conflict=dict(lookup)
            conflict[(signature(low),('9x1',3))]=frozenset(['Other'])
            self.assertIsNone(character_word_pair(low,high,conflict,allow_shared=True))
        for reads in ((('You','Yoo'),()), (('Other',),()), (('You',),('Other',))):
            with patch('item_glyphs.candidate_spellings',side_effect=reads):
                self.assertIsNone(character_word_pair(low,high,lookup,allow_shared=True))

    def test_candidate_replay_and_clipping(self):
        confirmed=0
        for i,row in rows():
            if i==4:continue
            kind='adena' if i in AMOUNTS else 'xp'
            expected=(AMOUNTS[i],) if kind=='adena' else (292,11)
            got=reward_candidate(row,kind)
            if got is not None:
                self.assertEqual(got,expected)
                confirmed+=1
            self.assertIsNone(reward_candidate(row[:,26:],kind))
        self.assertGreater(confirmed,0)

    def test_shared_shadow_comparison_cannot_change_event(self):
        from experimental_tahoma import compare_chat
        row=np.zeros((18,345,3),np.uint8)
        with patch('experimental_tahoma.active',return_value=True),patch('experimental_tahoma.chat_candidate',return_value=None),patch('experimental_tahoma.count') as count:
            with patch('chat_glyphs.reward_candidate',return_value=(999,)):
                self.assertIsNone(compare_chat(row,'adena',(97,)))
                count.assert_called_once_with('shared_glyph_adena_disagree')
            count.reset_mock()
            with patch('chat_glyphs.reward_candidate',side_effect=ValueError):
                self.assertIsNone(compare_chat(row,'adena',(97,)))
                count.assert_called_once_with('shared_glyph_adena_error')
