"""Lossless native 370/370 evidence from 0.63.45, not WebP training.

Only exact 140/175 threshold levels from the exported centre crop.
This is a targeted regression witness, not an independent accuracy test.
"""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from font_library import VITAL_VARIANTS,status_lookup,mask_string
from vital_digits import LOOKUP,decode,recognise_vital_gray,recognise_vital_pair,native_miss_evidence
from vital_monitor import VitalMonitor
from leveling import binding_for
from test_v06 import TARGET
from test_vital_miss_evidence import gray_for

DATA='eJzlkFEOwCAIQ23vf2gzwQwYurHPjUSLvtAmtPaPIqkiDUSO7oY/jwgHFNXnjpdzdPw0NlYLXijMCfrLWWe8VHE30SjnbzLMnWZEXvN3q+HVM+eVENpVjI8hwJ5/sTrmfgDE'

class Native370Tests(unittest.TestCase):
    def test_exact_new_variant_resolves_both_native_sevens(self):
        gray=gray_for(DATA)
        for left in (39,71):
            self.assertEqual(mask_string(gray[2:10,left:left+5]>=175),next(iter(VITAL_VARIANTS[175])))
        original={t:dict(v) for t,v in LOOKUP.items()}
        for key in VITAL_VARIANTS[175]:original[175].pop(key)
        self.assertEqual(decode(gray>=140,140),(370,370))
        self.assertIsNone(decode(gray>=175,175,original[175]))
        self.assertIsNone(recognise_vital_gray(gray,1.,original))
        self.assertEqual(recognise_vital_gray(gray,1.),(370,370))
        self.assertEqual(decode(gray>=175,175),(370,370))
        self.assertNotIn(next(iter(VITAL_VARIANTS[175])),status_lookup('percent',175))
        self.assertTrue(all(not t['unknown_glyphs'] for t in native_miss_evidence(gray,1.)['thresholds']))

    def test_fill_edges_and_unverified_shapes_remain_rejected(self):
        gray=gray_for(DATA)
        self.assertIsNone(recognise_vital_gray(gray,.8))
        damaged=gray.copy();damaged[0,50]=175
        self.assertIsNone(recognise_vital_gray(damaged,1.))
        damaged=gray.copy();damaged[4,41]=175 # unobserved high-mask variation
        self.assertIsNone(recognise_vital_gray(damaged,1.))
        self.assertIsNone(recognise_vital_gray(gray[:,:84],1.))

    def test_monitor_displays_pair_without_fallback_even_if_worker_busy(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False)
        a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.ocr_busy={'hp'}
        frame=np.zeros((12,246,3),np.uint8)
        frame[:,73:173]=gray_for(DATA)[:,:,None]
        m.frames.put((key,10,frame));m.next_capture=20
        with patch('vital_monitor.bar_fraction',return_value=1.),patch('vital_monitor.threading.Thread') as worker:
            self.assertEqual(m.tick(a,config,1,10)['hp'],('HP','370/370 - 100%'))
            worker.assert_not_called()

    def test_diagnostics_distinguish_fill_mismatch_from_threshold_failure(self):
        gray=gray_for(DATA)
        report=native_miss_evidence(gray,1.)
        self.assertEqual(report['pair_outcome'],'verified')
        self.assertEqual([x['decoded_pair'] for x in report['thresholds']],[[370,370]]*2)
        self.assertTrue(all(x['fill_compatible'] for x in report['thresholds']))
        report=native_miss_evidence(gray,.8)
        self.assertEqual(report['pair_outcome'],'fill_mismatch')
        self.assertFalse(any(x['fill_compatible'] for x in report['thresholds']))
        self.assertIsNone(recognise_vital_gray(gray,.8))
        broken=gray.copy();broken[2,39]=140 # remove a verified top-left pixel, not the known 7 variation
        report=native_miss_evidence(broken,1.)
        self.assertEqual(report['pair_outcome'],'single_threshold')
        self.assertEqual(report['thresholds'][0]['decoded_pair'],[370,370])
        self.assertIsNone(report['thresholds'][1]['decoded_pair'])
        self.assertIsNone(recognise_vital_gray(broken,1.))

    def test_diagnostic_threshold_disagreement_never_authorizes_pair(self):
        gray=gray_for(DATA)
        with patch('vital_digits.decode',side_effect=[(370,370),(379,379)]):
            report=native_miss_evidence(gray,1.)
        self.assertEqual(report['pair_outcome'],'threshold_conflict')
        self.assertTrue(all(x['fill_compatible'] for x in report['thresholds']))
        self.assertNotEqual(report['thresholds'][0]['decoded_pair'],report['thresholds'][1]['decoded_pair'])
        from vital_digits import _native_mask_pair
        _native_mask_pair.cache_clear()
        try:
            with patch('vital_digits.decode',side_effect=[(370,370),(379,379)]):
                self.assertIsNone(recognise_vital_gray(gray,1.))
        finally:_native_mask_pair.cache_clear()
