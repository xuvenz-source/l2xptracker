"""The independent exact context experiment must never weaken numeric reads."""
import unittest
from unittest.mock import patch
import numpy as np
from contextual_glyph_replay import contextual_details,reward_details,run_context_replay
from paired_glyphs import _paired_packed
from historical_glyph_batch2 import reward_cases
from test_paired_reward_glyphs import synthetic_adena

class ContextualGlyphReplayTests(unittest.TestCase):
    def test_independent_agreement_and_conflicting_spellings(self):
        lo=np.ones((9,3),bool);hi=lo.copy()
        ctx=(lo,hi,None,None,{}, {},[])
        for reads,expected in (([('have',),('have',)],('have','independent_agreement')),
                               ([('have',),('haye',)],(None,'independent_conflict')),
                               ([('have','haye'),('have',)],(None,'independent_ambiguous')),
                               ([(),('have',)],(None,'independent_missing')),
                               ([('123',),('123',)],(None,'not_contextual'))):
            with patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')),patch('paired_glyphs._anchor_context',return_value=ctx),patch('contextual_glyph_replay.distinct_spellings',side_effect=reads):
                self.assertEqual(contextual_details(lo,hi,'adena'),expected)

    def test_strict_success_and_structural_failure_skip_alternate(self):
        lo=np.ones((9,3),bool)
        for output,expected in ((('have','verified'),('have','strict')),
                                ((None,'boundary'),(None,'boundary')),
                                ((None,'non_nested'),(None,'non_nested'))):
            with patch('paired_glyphs.paired_word_details',return_value=output),patch('contextual_glyph_replay.distinct_spellings') as read:
                self.assertEqual(contextual_details(lo,lo,'adena'),expected)
                read.assert_not_called()

    def test_numeric_fields_never_use_contextual_recovery(self):
        row=synthetic_adena('123')
        with patch('contextual_glyph_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('earned','strict'),('Adena.','strict')]) as context,patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')) as digits:
            value,reason,tokens=reward_details(row,'adena',alternate=True)
            self.assertIsNone(value)
            self.assertEqual(reason,'number_no_common_segmentation')
            self.assertEqual(context.call_count,4)
            self.assertEqual(digits.call_count,1)
            self.assertEqual(digits.call_args.kwargs['max_gap'],4)
        with patch('contextual_glyph_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('earned','strict'),('Adena.','strict')]),patch('paired_glyphs.paired_word_details',return_value=('0123','verified')):
            self.assertEqual(reward_details(row,'adena',alternate=True)[:2],(None,'grammar'))

    def test_layout_gate_never_reaches_alternate(self):
        row=synthetic_adena('123');row[0,4]=(255,255,0)
        with patch('contextual_glyph_replay.contextual_details') as context:
            self.assertEqual(reward_details(row,'adena',alternate=True),(None,'edge_pixels',()))
            context.assert_not_called()

    def test_replay_numeric_parity_and_cache_isolation(self):
        report=run_context_replay()
        for name,count in (('batch2_reserved',7),('earlier_reserved',5),('reserved_words',26)):
            self.assertEqual(sum(report['transitions'][name].values()),count)
            self.assertEqual(report['strict'][name]['cases'],count)
            self.assertEqual(report['alternate'][name]['cases'],count)
            if name!='reserved_words':
                self.assertEqual(report['strict'][name]['numeric_tokens'],report['alternate'][name]['numeric_tokens'])
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_context_replay(),report)

    def test_context_observations_are_new_and_source_separate(self):
        from collections import Counter
        from historical_context_data import observations
        from historical_glyph_batch2_data import observations as previous
        from historical_glyph_batch2 import unpack,word_cases
        from historical_glyph_replay import validation_rows
        entries=observations()
        self.assertEqual(Counter(x[1] for x in entries),{'adena':19,'xp':15})
        keys={tuple(x[1:]) for x in entries}
        self.assertEqual(len(keys),34)
        self.assertFalse(keys & {tuple(x[1:]) for x in previous()})
        validation={r[0] for r in list(reward_cases())+list(word_cases())}
        self.assertFalse(validation & {r[0] for r in entries})
        for _,profile,label,h,w,lo,hi in entries:
            a,b=unpack(h,w,lo),unpack(h,w,hi)
            self.assertFalse(np.any(b & ~a))
            self.assertTrue(a[:,0].any() and a[:,-1].any() and b[:,0].any() and b[:,-1].any())
        report=run_context_replay()
        self.assertEqual(report['new_observations'],{'adena':19,'xp':15})
        for stats in report['training_replay'].values():
            self.assertEqual(sum(stats.values()),34)
        for group,count in (('batch2_reserved',7),('earlier_reserved',5),('reserved_words',26)):
            self.assertEqual(sum(report['expansion_transitions'][group].values()),count)

    def test_adversarial_replays_preserve_rejection(self):
        report=run_context_replay()['synthetic_negatives']
        for mode in ('previous','strict','alternate'):
            result=report[mode]
            self.assertEqual(result['cases'],60)
            self.assertEqual(result['outcomes'],{'correct_reject':60})
            self.assertEqual(result['false_accepts'],[])
            self.assertEqual(set(result['by_variant']),{'swapped_context','word_in_numeric_slot',
                'clipped_left','edge_ink','wrong_colour'})
            self.assertTrue(all(x=={'correct_reject':12} for x in result['by_variant'].values()))

    def test_context_only_item_replay_recovers_both_disputed_charcoal_rows(self):
        from contextual_glyph_replay import personal_item_context_details
        from test_bundle_06353_1235_green import cases
        from shared_item import strict_item_candidate
        for number,name,reads,row,_,_ in cases():
            with self.subTest(row=number):
                result,reason=personal_item_context_details(row)
                if result is not None:self.assertEqual(result,('You',name,1))
                if number in (1,2):
                    self.assertEqual((result,reason),(('You','Charcoal',1),'candidate'))
                    self.assertIsNone(strict_item_candidate(row,'item',('You have obtained Charcoal.',('implicit',('You','Charcoal',1)))))

    def test_item_context_alternate_cannot_supply_name_or_stack_quantity(self):
        from contextual_glyph_replay import personal_item_context_details
        word=np.ones((9,2),bool)
        layout=lambda:(word,word,[(0,2)]*4)
        with patch('contextual_glyph_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('obtained','strict')]) as context,patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')) as name:
            self.assertEqual(personal_item_context_details(word,_layout_for=layout),(None,'name_no_common_segmentation'))
            self.assertEqual(context.call_count,3)
            name.assert_called_once()
        with patch('contextual_glyph_replay.contextual_details',side_effect=[('You','strict'),('have','strict'),('obtained','strict')]),patch('paired_glyphs.paired_word_details',return_value=('2 Thread.','verified')):
            self.assertEqual(personal_item_context_details(word,_layout_for=layout),(None,'grammar'))
