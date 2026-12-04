"""Targeted OCR gap observations and conservative green quantity replay."""
import unittest
from unittest.mock import patch
import numpy as np
from targeted_glyph_data import OBSERVATIONS,QUANTITY_VALIDATION
from targeted_glyph_replay import quantity_details,quantity_diagnosis,distinct_quantity_summary,run_targeted_replay
from historical_glyph_batch2 import unpack,reward_cases,word_cases
from historical_glyph_replay import validation_rows
from paired_glyphs import _paired_packed

class TargetedGlyphTests(unittest.TestCase):
    def test_exact_training_masks_and_separate_sources(self):
        self.assertEqual(len(OBSERVATIONS),6)
        sources={x[0] for x in OBSERVATIONS}
        self.assertEqual(len(sources),6)
        self.assertFalse(sources & {x[0] for x in QUANTITY_VALIDATION})
        self.assertFalse(sources & {x[0] for x in list(reward_cases())+list(word_cases())+list(validation_rows())})
        for _,p,label,h,w,lo,hi in OBSERVATIONS:
            a,b=unpack(h,w,lo),unpack(h,w,hi)
            self.assertFalse(np.any(b & ~a))
            self.assertTrue(a[:,0].any() and a[:,-1].any() and b[:,0].any() and b[:,-1].any())

    def test_quantity_requires_positive_exact_numeric_token(self):
        a=np.ones((9,3),bool)
        for value,reason,expected in (
            ('23','verified',(23,'candidate')),
            ('0','verified',(None,'quantity_grammar')),
            ('02','verified',(None,'quantity_grammar')),
            ('1234567890','verified',(None,'quantity_grammar')),
            ('2O','verified',(None,'quantity_grammar')),
            (None,'ambiguous_segmentation',(None,'ambiguous_segmentation'))):
            with patch('paired_glyphs.paired_word_details',return_value=(value,reason)) as read:
                self.assertEqual(quantity_details(a,a),expected)
                read.assert_called_once_with(a,a,'item')

    def test_targeted_replay_reports_denominators_and_rejects_controls(self):
        report=run_targeted_replay()
        self.assertEqual(report['observations'],6)
        self.assertEqual(report['quantity_source_rows'],7)
        self.assertEqual(report['distinct_quantity_pairs'],6)
        for mode in ('previous','expanded'):
            for group,count in (('rewards',12),('words',26),('quantities',7),('synthetic_negatives',60)):
                self.assertEqual(report[mode][group]['cases'],count)
                self.assertEqual(sum(report[mode][group]['outcomes'].values()),count)
            self.assertEqual(report[mode]['synthetic_negatives']['outcomes'],{'correct_reject':60})
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_targeted_replay(),report)

    def test_independent_threshold_diagnosis_never_supplies_numeric_vote(self):
        mask=np.ones((9,1),bool)
        key=np.packbits(mask).tobytes()
        lookup=lambda p,t,h:{1:{key:{'2'}}} if t==230 else {}
        report=quantity_diagnosis(mask,mask,2,lookup=lookup)
        self.assertEqual(report['status'],'threshold_reports')
        self.assertEqual(report['thresholds'][0]['reference_state'],'matches_reference')
        self.assertEqual(report['thresholds'][1]['reference_state'],'missing')
        self.assertEqual(report['thresholds'][1]['gap']['status'],'unverified_single_token')
        with patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')):
            self.assertEqual(quantity_details(mask,mask),(None,'no_common_segmentation'))
        self.assertEqual(quantity_diagnosis(mask,mask,'02',lookup=lookup),{'status':'invalid_reference'})
        self.assertEqual(quantity_diagnosis(mask[:8],mask[:8],2,lookup=lookup),{'status':'geometry'})

    def test_distinct_quantity_denominators_and_conflicting_labels(self):
        a=np.ones((9,1),bool)
        b=a.copy();b[4,0]=False
        cases=[('a',2,a,a),('b',2,a,a),('c',3,b,b)]
        details=[dict(source=s,expected=v,outcome='correct') for s,v,_,_ in cases]
        report=distinct_quantity_summary(cases,details)
        self.assertEqual(report['source_rows'],3)
        self.assertEqual(report['distinct_pairs'],2)
        self.assertEqual(report['outcomes'],{'correct':2})
        cases.append(('d',4,b,b));details.append(dict(source='d',expected=4,outcome='wrong'))
        report=distinct_quantity_summary(cases,details)
        self.assertEqual(report['outcomes'],{'correct':1,'conflicting_reference':1})
        self.assertEqual(report['conflicting_reference_sources'],[['c','d']])
        with self.assertRaises(ValueError):distinct_quantity_summary(cases,details[:-1])

    def test_real_quantity_replays_report_distinct_counts_and_abstentions(self):
        report=run_targeted_replay()
        for mode in ('previous','expanded'):
            summary=report['distinct_quantity_outcomes'][mode]
            self.assertEqual(summary['source_rows'],7)
            self.assertEqual(summary['distinct_pairs'],6)
            self.assertEqual(sum(summary['outcomes'].values()),6)
            self.assertEqual(summary['conflicting_reference_sources'],[])
        for row in report['details']['quantities']:
            self.assertEqual(row['diagnostic'] is None,row['candidate'] is not None)
