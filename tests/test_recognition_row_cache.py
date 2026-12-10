"""Offline row routing: preserve decisions and independent OCR votes."""
import unittest
from unittest.mock import patch,Mock
import numpy as np
from recognition_row_cache import result_reader
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS


def row(kind):
    rgb=np.zeros((21,300,3),np.uint8)
    rgb[4:16,10:250]=(255,0,255) if kind=='xp' else (255,255,0)
    return rgb


class RowCacheTests(unittest.TestCase):
    def test_abstention_and_candidate_cached_but_exception_retryable(self):
        for value in (None,(1622,82)):
            build=Mock(side_effect=[RuntimeError('retry'),value])
            read=result_reader(build)
            with self.assertRaises(RuntimeError):read()
            self.assertEqual(read(),value);self.assertEqual(read(),value)
            self.assertEqual(build.call_count,2)
        other=result_reader(lambda:(2,1))
        self.assertEqual(other(),(2,1))

    def test_xp_abstention_reused_without_changing_votes_or_result(self):
        line='You have acquired 1622 XP and 82 SP.'
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.recognise_small_reward',return_value=None) as small,patch('tracker.recognise_numeric',return_value=None),patch('tracker.strict_reward',return_value=None),patch('tracker.single_ocr',return_value=line) as ocr:
            actual=list(configured_ocr_rows([row('xp'),row('xp')],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(actual,[('line',line)]*2)
            self.assertEqual(small.call_count,2)
            self.assertEqual(ocr.call_count,6)

    def test_failed_early_xp_reader_retries_at_conflict_check(self):
        line='You have acquired 1622 XP and 62 SP.'
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.recognise_small_reward',side_effect=[RuntimeError('retry'),(1622,82)]) as small,patch('tracker.recognise_numeric',return_value=None),patch('tracker.strict_reward',return_value=None),patch('tracker.single_ocr',return_value=line):
            actual=list(configured_ocr_rows([row('xp')],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(actual[0][0],'xp_partial')
            self.assertEqual(small.call_count,2)

    def test_templates_disabled_still_runs_conflict_verification(self):
        line='You have acquired 1622 XP and 62 SP.'
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.recognise_small_reward',return_value=(1622,82)) as small,patch('tracker.strict_reward',return_value=None),patch('tracker.single_ocr',return_value=line):
            actual=list(configured_ocr_rows([row('xp')],CUSTOM_COLOURS,use_templates=False))
            self.assertEqual(actual[0][0],'xp_partial')
            self.assertEqual(small.call_count,1)

    def test_adena_shared_candidate_reused_for_diagnostics(self):
        line='You have earned 185 Adena.'
        with patch('tracker.tahoma_active',return_value=True),patch('experimental_tahoma.active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('verified_rewards_06330.recognise',return_value=None),patch('tracker.recognise_numeric',return_value=None),patch('chat_glyphs.reward_candidate',return_value=(185,)) as shared,patch('experimental_tahoma.chat_candidate',return_value=None),patch('experimental_tahoma.count') as count,patch('tracker.single_ocr',return_value=line) as ocr:
            actual=list(configured_ocr_rows([row('adena'),row('adena')],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(actual,[('line',line)]*2)
            self.assertEqual(shared.call_count,2)
            self.assertEqual(ocr.call_count,4)
            self.assertEqual(sum(c.args==('shared_glyph_adena_agree',) for c in count.call_args_list),2)

    def test_generated_shadow_reuses_baseline_but_remains_independent(self):
        line='You have earned 185 Adena.'
        with patch('tracker.tahoma_active',return_value=True),patch('experimental_tahoma.active',return_value=True),patch('tracker.recognise_small_reward',return_value=None),patch('verified_rewards_06330.recognise',return_value=None),patch('tracker.recognise_numeric',return_value=None),patch('tracker.recognise_native_chat',return_value=None) as native,patch('chat_native.recognise',side_effect=AssertionError('baseline must be reused')),patch('chat_glyphs.reward_candidate',return_value=(185,)),patch('experimental_tahoma.chat_candidate',return_value=(999,)) as generated,patch('experimental_tahoma.count') as count,patch('tracker.single_ocr',return_value=line):
            actual=list(configured_ocr_rows([row('adena')],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(actual,[('line',line)])
            self.assertEqual(native.call_count,1)
            generated.assert_called_once()
            count.assert_any_call('chat_new_disagree')

    def test_exact_xp_fallback_only_calls_eligible_geometry(self):
        from xp_exact17 import recognise_fallback
        for height,edges,expected in ((16,(False,False),(0,1,0)),
                                      (16,(True,True),(0,0,1)),
                                      (16,(True,False),(0,0,0)),
                                      (17,(False,False),(1,1,0)),
                                      (17,(True,True),(1,0,1)),
                                      (17,(True,False),(1,0,0)),
                                      (19,(False,False),(0,1,0))):
            rgb=np.zeros((height,345,3),np.uint8)
            masks={t:np.zeros(rgb.shape[:2],bool) for t in (235,245)}
            for t,edge in zip(masks,edges):masks[t][-1,100]=edge
            with patch('xp_exact17.recognise',return_value=None) as exact,patch('xp_exact17.recognise_padded',return_value=None) as padded,patch('xp_exact17.recognise_descender_edge',return_value=None) as edge:
                self.assertEqual(recognise_fallback(rgb,_mask_for=masks.__getitem__),(None,None))
                self.assertEqual((exact.call_count,padded.call_count,edge.call_count),expected)

if __name__=='__main__':unittest.main()
