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


    def test_strict_reward_shadow_is_bounded_non_authorizing_and_measured(self):
        from experimental_tahoma import compare_paired_reward
        from performance_stats import PerformanceStats
        stats=PerformanceStats();row=np.zeros((18,345,3),np.uint8)
        with patch('experimental_tahoma.active',return_value=True),patch('experimental_tahoma.count') as count,patch('performance_stats.performance',stats),patch('paired_reward_glyphs.candidate_details',side_effect=[((97,),'candidate'),((999,),'candidate'),((97,),'candidate'),(None,'word_layout'),(None,'unexpected private text'),RuntimeError('failed')]):
            for expected in ((97,),(97,),None,(97,),(97,),(97,)):
                self.assertIsNone(compare_paired_reward(row,'adena',expected))
            self.assertEqual([call.args[0] for call in count.call_args_list
                              if call.args[0].startswith('paired_reward_')],[
                'paired_reward_adena_agree','paired_reward_adena_disagree','paired_reward_adena_unconfirmed',
                'paired_reward_adena_abstain','paired_reward_adena_reason_word_layout',
                'paired_reward_adena_abstain','paired_reward_adena_reason_unknown','paired_reward_adena_error'])
            self.assertEqual([call.args[0] for call in count.call_args_list
                              if call.args[0].startswith('expanded_reward_')],
                             ['expanded_reward_adena_abstain','expanded_reward_adena_reason_glyph_height']*6)
        self.assertEqual(stats.operation('recognition_expanded_reward_shadow')['calls'],6)
        report=stats.operation('recognition_paired_reward_shadow')
        self.assertEqual(report['calls'],6)
        self.assertEqual(report['errors'],1)
        with patch('experimental_tahoma.active',return_value=False),patch('paired_reward_glyphs.candidate_details') as decode:
            compare_paired_reward(row,'adena',(97,))
            decode.assert_not_called()

    def test_live_paired_reward_shadow_requires_evidence_and_never_changes_result(self):
        from unittest.mock import Mock
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from test_small_xp_spacing import rows
        _,row=next(rows())
        for evidence in (None,Mock()):
            with self.subTest(evidence=evidence is not None):
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.compare_chat'),patch('experimental_tahoma.compare_paired_reward',return_value=(999,)) as compare:
                    self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,evidence=evidence)),[('template_line','You have acquired 292 XP and 11 SP.')])
                    if evidence is None:compare.assert_not_called()
                    else:
                        self.assertEqual(compare.call_count,1)
                        self.assertEqual(compare.call_args.args[1:],('xp',(292,11)))
