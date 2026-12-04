"""Expanded reward shadow remains isolated and matches offline research."""
import unittest
from unittest.mock import patch
import numpy as np
import paired_glyphs as paired
import expanded_reward_shadow as shadow
from contextual_glyph_replay import structural_negatives
from targeted_glyph_replay import run_targeted_replay
from historical_glyph_batch2 import reward_cases
from historical_glyph_replay import validation_rows
from test_paired_reward_glyphs import synthetic_adena
from performance_stats import PerformanceStats

class ExpandedRewardShadowTests(unittest.TestCase):
    def test_exact_parity_with_targeted_experiment_and_negatives(self):
        report=run_targeted_replay()
        cases=list(reward_cases())+list(validation_rows())
        for case,expected in zip(cases,report['details']['rewards']):
            source,p,row,_=case
            self.assertEqual(shadow.candidate_details(row,p),(expected['candidate'],expected['reason']))
        for _,p,variant,row in structural_negatives(cases):
            self.assertIsNone(shadow.candidate_details(row,p)[0],variant)
        self.assertEqual(report['expanded']['rewards']['outcomes'],{'correct':12})

    def test_new_bundle_reward_parity_with_historical_followup(self):
        from bundle_06344_1339_replay import cases,reward_row,run_bundle_replay
        expected={r['row']:r for r in run_bundle_replay()['targeted_followup']['details'] if r['profile']!='item'}
        actual=[]
        for number,profile,label,low,high in cases():
            if profile=='item':continue
            candidate,reason=shadow.candidate_details(reward_row(profile,low,high),profile)
            self.assertEqual((candidate,reason),(expected[number]['candidate'],expected[number]['reason']))
            self.assertTrue(candidate is None or candidate==label)
            actual.append(candidate)
        self.assertEqual(len(actual),14)
        self.assertEqual(sum(x is not None for x in actual),12)

    def test_indexes_and_caches_are_separate(self):
        row=synthetic_adena('123')
        baseline=paired.profile_index('adena',180,9)
        frozen={w:{k:frozenset(v) for k,v in bucket.items()} for w,bucket in baseline.items()}
        before=paired._paired_packed.cache_info()
        shadow._shadow_word.cache_clear()
        self.assertEqual(shadow.candidate_details(row,'adena'),((123,),'candidate'))
        self.assertEqual(paired._paired_packed.cache_info(),before)
        self.assertEqual(baseline,frozen)
        self.assertIsNot(shadow.expanded_index('adena',180,9),baseline)
        self.assertLessEqual(shadow.cache_summary()['entries'],512)
        self.assertEqual(shadow.cache_summary()['index_capacity'],8)

    def test_evidence_gated_comparison_counts_separate_outcomes_and_errors(self):
        from experimental_tahoma import compare_paired_reward
        row=synthetic_adena('123');stats=PerformanceStats()
        with patch('experimental_tahoma.active',return_value=True),patch('experimental_tahoma.count') as count,patch('performance_stats.performance',stats),patch('paired_reward_glyphs.candidate_details',side_effect=RuntimeError('strict failure')),patch('expanded_reward_shadow.candidate_details',return_value=((123,),'candidate')):
            self.assertIsNone(compare_paired_reward(row,'adena',(123,)))
            count.assert_any_call('paired_reward_adena_error')
            count.assert_any_call('expanded_reward_adena_agree')
        self.assertEqual(stats.report()['operations']['recognition_expanded_reward_shadow']['calls'],1)
        with patch('experimental_tahoma.active',return_value=False),patch('expanded_reward_shadow.candidate_details') as read:
            compare_paired_reward(row,'adena',(123,))
            read.assert_not_called()
        with patch('experimental_tahoma.active',return_value=True),patch('experimental_tahoma.count') as count,patch('expanded_reward_shadow.candidate_details',return_value=(None,'unbounded text')):
            compare_paired_reward(row,'adena',None)
            count.assert_any_call('expanded_reward_adena_reason_unknown')

    def test_no_tracker_event_changes_with_shadow_disagreement(self):
        from tracker import configured_ocr_rows
        from chat_style import CUSTOM_COLOURS
        from test_small_xp_spacing import rows
        _,row=next(rows())
        class Evidence:
            def record(self,*args,**kwargs):pass
        with patch('experimental_tahoma.active',return_value=True),patch('expanded_reward_shadow.candidate_details',return_value=((999,99),'candidate')) as read,patch('tracker.single_ocr',side_effect=AssertionError('native reward')):
            baseline=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            read.assert_not_called()
            observed=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True,evidence=Evidence()))
            read.assert_called_once()
        self.assertEqual(baseline,observed)

    def test_shadow_benchmark_reports_cpu_wall_and_correct_denominators(self):
        from benchmark_recognition import expanded_shadow_benchmark
        report=expanded_shadow_benchmark(1)
        for mode in ('strict','expanded'):
            data=report[mode]
            self.assertEqual(data['cases'],12)
            self.assertEqual(sum(data['outcomes'].values()),12)
            self.assertLessEqual(data['cache']['entries'],data['cache']['capacity'])
            for temp in ('cold','warm'):
                self.assertGreaterEqual(data['timings'][temp]['median_wall_ms_per_row'],0)
                self.assertGreaterEqual(data['timings'][temp]['median_thread_cpu_ms_per_row'],0)
        self.assertEqual(report['expanded']['outcomes'],{'correct':12})
        self.assertEqual(shadow._shadow_word.cache_info().currsize,0)
        self.assertEqual(paired._paired_packed.cache_info().currsize,0)

    def test_reward_training_decodes_only_relevant_profiles_and_deduplicates(self):
        from historical_glyph_training import TRAINING,decode,observations
        with patch('historical_glyph_training.decode',wraps=decode) as load:
            entries=list(observations(profiles=('xp','adena')))
            self.assertEqual([call.args[0] for call in load.call_args_list],
                             [TRAINING['xp'],TRAINING['adena']])
        self.assertEqual({record[1] for record in entries},{'xp','adena'})
        self.assertEqual(len(entries),130)
        shadow._training.cache_clear()
        try:
            with patch('expanded_reward_shadow.observations',wraps=observations) as read:
                groups=shadow._training()
                self.assertEqual(set(groups),{'xp','adena'})
                self.assertEqual(set(read.call_args.kwargs['profiles']),{'xp','adena'})
                self.assertTrue(all(len(rows)==len(set(rows)) for rows in groups.values()))
        finally:
            shadow._training.cache_clear()

    def test_followup_reward_profiles_and_fresh_structural_negatives(self):
        from fresh_targeted_glyph_data import OBSERVATIONS
        from bundle_06344_1339_replay import cases,reward_row
        groups=shadow._training()
        for source,p,label,h,w,lo,hi in OBSERVATIONS:
            if p in groups:self.assertIn((label,h,w,lo,hi),groups[p])
        self.assertNotIn('item',groups)
        rewards=[(str(n),p,reward_row(p,lo,hi),label)
                 for n,p,label,lo,hi in cases() if p!='item']
        negatives=list(structural_negatives(rewards))
        self.assertEqual(len(negatives),70)
        for source,p,variant,row in negatives:
            with self.subTest(source=source,profile=p,variant=variant):
                self.assertIsNone(shadow.candidate_details(row,p)[0])

    def test_unresolved_fresh_numeric_token_remains_unverified(self):
        from bundle_06344_1339_replay import cases,reward_row
        from paired_reward_glyphs import _reward_geometry
        for n,p,label,lo,hi in cases():
            if n!=3:continue
            row=reward_row(p,lo,hi)
            geometry,reason=_reward_geometry(row,p)
            self.assertIsNotNone(geometry,reason)
            low,high,spans=geometry
            a,b=spans[6]
            self.assertEqual(shadow.word_details(low[:,a:b],high[:,a:b],p,numeric=True),
                             (None,'no_common_segmentation'))
            self.assertIsNone(shadow.candidate_details(row,p)[0])
            break
        else:self.fail('Missing SP regression fixture')
