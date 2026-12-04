"""Full-bar fill research: aggregate colour occupancy, never recognition authority."""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from vitals import bar_fraction,fill_colour_evidence
from vital_monitor import VitalMonitor
from session_pause import PauseGate
from leveling import binding_for
from test_v06 import TARGET
from test_native_vital_1536 import CASES
from test_vital_miss_evidence import gray_for

class FillColourEvidenceTests(unittest.TestCase):
    def test_production_exact_and_relaxed_only_a_hypothesis(self):
        # Synthetic example of bright leading pixels followed by darker
        # blue fill. Not a reconstruction of the user's missing full bar.
        bar=np.zeros((10,153,3),np.uint8)
        bar[:,:8]=(10,20,180)
        bar[:,8:17]=(30,35,95)
        report=fill_colour_evidence(bar,'mp')
        profiles=report['profiles']
        self.assertEqual(profiles[0]['candidate_fraction'],bar_fraction(bar,'mp'))
        self.assertAlmostEqual(bar_fraction(bar,'mp'),8/153)
        self.assertAlmostEqual(profiles[2]['candidate_fraction'],17/153)
        for p in profiles:
            self.assertEqual(len(p['column_counts']),153)
            self.assertEqual(len(p['row_counts']),10)
            self.assertEqual(sum(p['column_counts']),sum(p['row_counts']))

    def test_production_parity_and_bounded_geometry(self):
        rng=np.random.default_rng(6346)
        for kind in ('hp','mp'):
            for bar in (np.zeros((10,153,3),np.uint8),rng.integers(0,256,(10,153,3),dtype=np.uint8)):
                self.assertEqual(fill_colour_evidence(bar,kind)['profiles'][0]['candidate_fraction'],bar_fraction(bar,kind))
        for bar in (np.zeros((10,513,3),np.uint8),np.zeros((27,153,3),np.uint8),np.zeros((10,153,3),np.int16)):
            self.assertIsNone(fill_colour_evidence(bar,'mp'))

    def test_native_miss_retains_changed_outer_fill_even_with_identical_digits(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=Mock()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'mp':dict(left=0,top=1,width=153,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.next_capture=100;m.ocr_busy={'mp'}
        data=next(x[4] for x in CASES if x[0]=='mp' and x[1]==41)
        frame=np.zeros((12,153,3),np.uint8)
        frame[:,26:126]=gray_for(data)[:,:,None]
        frame[1:11,:8]=(10,20,180)
        second=frame.copy();second[1:11,8:17]=(30,35,95)
        with patch('vital_monitor.tahoma_active',return_value=False):
            for stamp,image in ((10.,frame),(10.25,second)):
                m.frames.put((key,stamp,image))
                self.assertEqual(m.tick(a,config,1,stamp)['mp'][1],'— - ~5%')
        history=m.native_miss_report()['history']['mp']
        self.assertEqual(len(history),2)
        self.assertEqual(history[0]['thresholds'],history[1]['thresholds'])
        self.assertNotEqual(history[0]['fill_colour_comparison'],history[1]['fill_colour_comparison'])
        self.assertEqual(history[0]['fill_colour_comparison']['profiles'][0]['candidate_fraction'],8/153)
        self.assertEqual(history[1]['fill_colour_comparison']['profiles'][0]['candidate_fraction'],8/153)
        self.assertEqual(history[1]['fill_colour_comparison']['profiles'][2]['candidate_fraction'],17/153)
        self.assertEqual(history[1]['pair_outcome'],'fill_mismatch')

    def test_refactored_fill_matches_pre_refactor_geometry(self):
        # Independent copy of the original production policy, not an
        # assertion comparing two callers of the same implementation.
        def original(bar,kind):
            r,g,b=bar.astype(np.int16).transpose(2,0,1)
            mask=(r>95)&(r-g>45)&(r-b>50) if kind=='hp' else (b>100)&(b-r>85)&(b-g>45)
            xs=np.flatnonzero(mask.sum(0)>=max(2,round(bar.shape[0]*.3)))
            if not len(xs) or xs[0]>max(5,round(bar.shape[0]*.5)):return None
            end=int(xs[-1])+1
            if len(xs)/end<.5:return None
            if len(xs)>1 and np.max(np.diff(xs))>75:return None
            return min(1.,end/bar.shape[1])
        rng=np.random.default_rng(6346)
        for kind,colour in (('hp',(180,20,20)),('mp',(10,20,180))):
            for h in (5,10,17,26):
                for w in (65,153,246,512):
                    samples=[rng.integers(0,256,(h,w,3),dtype=np.uint8)]
                    for start,stop in ((0,0),(0,1),(0,w//2),(0,w),(6,w),(w//2,w)):
                        bar=np.zeros((h,w,3),np.uint8);bar[:,start:stop]=colour
                        samples.append(bar)
                        broken=bar.copy();broken[:,w//4:3*w//4]=0
                        samples.append(broken)
                    for bar in samples:
                        expected=original(bar,kind)
                        self.assertEqual(bar_fraction(bar,kind),expected)
                        self.assertEqual(fill_colour_evidence(bar,kind)['profiles'][0]['candidate_fraction'],expected)
