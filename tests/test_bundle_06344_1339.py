"""Validate the detached 13:39 UTC capture cohort and reader comparison."""
import unittest
from collections import Counter
import numpy as np
from bundle_06344_1339_replay import cases,reward_row,item_name_details,run_bundle_replay
from paired_glyphs import _paired_packed
from chat_native import colour_mask

class Bundle1339Tests(unittest.TestCase):
    def test_source_rows_and_exact_reward_masks(self):
        cohort=list(cases())
        self.assertEqual([x[0] for x in cohort],list(range(1,23)))
        self.assertEqual(Counter(x[1] for x in cohort),{'item':8,'xp':5,'adena':9})
        for _,p,label,lo,hi in cohort:
            self.assertFalse(np.any(hi & ~lo))
            if p=='item':
                self.assertNotIn(' obtained ',label)
                self.assertNotIn(' has ',label)
            else:
                row=reward_row(p,lo,hi)
                for t,mask in zip((235,245) if p=='xp' else (180,195),(lo,hi)):
                    self.assertTrue(np.array_equal(colour_mask(row,p,t)[4:-4,4:-4],mask))

    def test_replay_counts_and_cache_isolation(self):
        report=run_bundle_replay()
        for name in ('baseline','expanded','targeted'):
            mode=report[name]
            self.assertEqual(mode['source_rows'],22)
            self.assertLessEqual(mode['distinct_pairs'],22)
            self.assertEqual({p:sum(c.values()) for p,c in mode['source_outcomes'].items()},
                             {'item':8,'xp':5,'adena':9})
            self.assertEqual(sum(sum(c.values()) for c in mode['distinct_outcomes'].values()),
                             mode['distinct_pairs'])
            self.assertEqual(sum(mode['token_outcomes']['xp'].values()),10)
            self.assertEqual(sum(mode['token_outcomes']['adena'].values()),9)
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_bundle_replay(),report)

    def test_name_suffix_geometry_cannot_invent_missing_words(self):
        _,_,_,lo,hi=next(cases())
        self.assertEqual(item_name_details(lo,np.zeros_like(hi),True),(None,'word_bounds',()))

    def test_followup_shapes_match_the_audited_spans_from_separate_sources(self):
        from fresh_targeted_glyph_data import OBSERVATIONS
        from bundle_gap_audit import token_geometry
        from historical_glyph_batch2 import unpack
        cohort={n:(p,lo,hi) for n,p,_,lo,hi in cases()}
        targets=((7,4,0,5),(14,0,0,7),(14,4,0,7),(17,3,14,20),(13,0,0,7),(16,0,0,7))
        self.assertEqual(len(OBSERVATIONS),6)
        for (source,p,label,h,w,lo,hi),(row,i,start,stop) in zip(OBSERVATIONS,targets):
            self.assertFalse(source.startswith('20261204T133904'))
            profile,a,b=cohort[row]
            self.assertEqual(profile,p)
            geometry,reason=token_geometry(p,a,b)
            self.assertIsNotNone(geometry,reason)
            a,b,spans=geometry
            left,right=spans[i]
            self.assertLessEqual(left+stop,right)
            for mask,bits in ((a,lo),(b,hi)):
                self.assertFalse(mask[h:,left+start:left+stop].any())
                np.testing.assert_array_equal(mask[:h,left+start:left+stop],unpack(h,w,bits))

    def test_followup_replay_keeps_original_results_and_checks_regressions(self):
        report=run_bundle_replay()
        prior=report['targeted'];new=report['targeted_followup']
        self.assertEqual(new['observations'],6)
        self.assertEqual(new['source_rows'],22)
        self.assertEqual(new['distinct_pairs'],prior['distinct_pairs'])
        for before,after in zip(prior['details'],new['details']):
            self.assertEqual(before['row'],after['row'])
            self.assertEqual(before['expected'],after['expected'])
            self.assertNotEqual(after['outcome'],'wrong')
            if before['outcome']=='correct':self.assertEqual(after['outcome'],'correct')
        self.assertEqual(sum(report['followup_transitions'].values()),22)
        self.assertEqual(new['source_outcomes'],{'item':{'correct':8},'xp':{'correct':4,'abstain':1},'adena':{'correct':9}})
        self.assertEqual([r['row'] for r in new['details'] if r['outcome']!='correct'],[3])
        self.assertEqual(_paired_packed.cache_info().currsize,0)
