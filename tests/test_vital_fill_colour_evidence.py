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

    def test_geometry_reasons_preserve_existing_abstentions(self):
        from vitals import _fill_geometry
        for ranges,reason in (((), 'no_qualified_columns'),
                              (((20,30),),'left_anchor_missing'),
                              (((0,5),(90,95)),'sparse_coverage'),
                              (((0,120),(200,246)),'disconnected_coverage'),
                              (((0,10),),'geometry_accepted')):
            columns=np.zeros(246,dtype=int)
            for a,b in ranges:columns[a:b]=10
            fraction,why=_fill_geometry(columns,10)
            self.assertEqual(why,reason)
            self.assertEqual(fraction,10/246 if reason=='geometry_accepted' else None)

    def test_missing_fill_diagnostics_do_not_schedule_numeric_ocr(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=Mock()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'mp':dict(left=0,top=1,width=153,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.next_capture=100
        frame=np.zeros((12,153,3),np.uint8)
        with patch('vital_monitor.fill_colour_evidence',wraps=fill_colour_evidence) as evidence,patch('vital_monitor.threading.Thread') as worker:
            for stamp in (10.,10.25):
                m.frames.put((key,stamp,frame.copy()))
                self.assertEqual(m.tick(a,config,1,stamp)['mp'][1],'— - —')
            evidence.assert_called_once()
            worker.assert_not_called()
            report=m.native_miss_report()
            self.assertEqual(report['bars'],{})
            self.assertEqual(report['missing_fill']['mp']['profiles'][0]['geometry_reason'],'no_qualified_columns')
            self.assertIsNone(report['missing_fill']['mp']['profiles'][0]['candidate_fraction'])
            report['missing_fill'].clear()
            self.assertIn('mp',m.native_miss_report()['missing_fill'])
            changed=frame.copy();changed[1:11,20:30]=(10,20,180)
            m.frames.put((key,10.5,changed));m.tick(a,config,1,10.5)
            self.assertEqual(evidence.call_count,2)
            self.assertEqual(m.native_miss_report()['missing_fill']['mp']['profiles'][0]['geometry_reason'],'left_anchor_missing')
            a.ocr_evidence=None
            m.tick(a,config,1,10.75)
            self.assertEqual(m.native_miss_report()['missing_fill'],{})
            worker.assert_not_called()

    def test_export_keeps_fill_only_evidence(self):
        from diagnostic_ui import DiagnosticActions
        app=DiagnosticActions();app.player=Mock()
        m=VitalMonitor();app.player.vital_monitor=m
        bar=np.zeros((10,153,3),np.uint8)
        self.assertIsNone(m.fraction_for('mp',bar))
        m.record_missing_fill('mp',bar)
        with patch('diagnostic_ui.tahoma_report',return_value={}),patch('status_telemetry.working_set',return_value=None):
            report=app.build_tahoma_report(include_resources=False)
        self.assertEqual(report['vital_native_misses'],m.native_miss_report())

    def test_missing_fill_history_is_bounded_detached_and_deduplicated(self):
        from vital_monitor import MISSING_FILL_HISTORY_LIMIT
        m=VitalMonitor()
        for start in range(20,20+MISSING_FILL_HISTORY_LIMIT+2):
            bar=np.zeros((10,153,3),np.uint8)
            bar[:,start:start+10]=(10,20,180)
            self.assertIsNone(m.fraction_for('mp',bar))
            m.record_missing_fill('mp',bar)
        history=m.native_miss_report()['missing_fill_history']['mp']
        self.assertEqual(len(history),MISSING_FILL_HISTORY_LIMIT)
        self.assertEqual(history[-1],m.native_miss_report()['missing_fill']['mp'])
        # Changing non-fill pixels does not create a new occupancy entry.
        bar[0,0]=(1,1,1)
        self.assertIsNone(m.fraction_for('mp',bar))
        m.record_missing_fill('mp',bar)
        self.assertEqual(m.native_miss_report()['missing_fill_history']['mp'],history)
        history.clear()
        self.assertEqual(len(m.native_miss_report()['missing_fill_history']['mp']),MISSING_FILL_HISTORY_LIMIT)
        m.clear_native_misses()
        self.assertEqual(m.native_miss_report()['missing_fill_history'],{})

    def test_missing_fill_retains_same_frame_digits_without_authorizing_display(self):
        from vital_digits import recognise_vital_gray,native_miss_evidence
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=Mock()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'mp':dict(left=0,top=1,width=153,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.next_capture=100
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.native_miss_evidence',wraps=native_miss_evidence) as evidence:
            for i,current in enumerate((37,39,39)):
                gray=gray_for(next(x[4] for x in CASES if x[0]=='mp' and x[1]==current))
                frame=np.zeros((12,153,3),np.uint8)
                frame[:,26:126]=gray[:,:,None]
                self.assertIsNone(recognise_vital_gray(gray,None))
                m.frames.put((key,10+i*.25,frame))
                self.assertEqual(m.tick(a,config,1,10+i*.25)['mp'][1],'— - —')
                self.assertEqual(m.readings['mp'],(None,None))
            worker.assert_not_called()
            self.assertEqual(evidence.call_count,2)
        history=m.native_miss_report()['missing_fill_history']['mp']
        self.assertEqual(len(history),2)
        self.assertEqual(history[0]['profiles'],history[1]['profiles'])
        for entry,current in zip(history,(37,39)):
            numeric=entry['numeric_comparison']
            self.assertIsNone(numeric['fill_fraction'])
            self.assertEqual(numeric['pair_outcome'],'fill_unavailable')
            for threshold in numeric['thresholds']:
                self.assertEqual(threshold['decoded_pair'],[current,367])
                self.assertIsNone(threshold['fill_compatible'])
        self.assertEqual(m.native_miss_report()['bars'],{})
        self.assertEqual(m.scheduler_report()['bars']['mp']['missing_fill_frames'],3)
        a.ocr_evidence=None
        m.tick(a,config,1,11)
        self.assertEqual(m.native_miss_report()['missing_fill_history'],{})

    def test_contiguous_band_slice_matches_indexed_columns_and_endpoints(self):
        from vitals import anchored_band_fraction,paired_endpoint_fraction,_fill_geometry
        rng=np.random.default_rng(6355)
        for h in (5,8,10,12,16,26):
            for w in (65,155,512):
                for _ in range(8):
                    n=int(rng.integers(max(5,(3*h+4)//5),h+1))
                    start=int(rng.integers(0,h-n+1));end=int(rng.integers(8,w+1))
                    high=np.zeros((h,w),bool)
                    high[start:start+n,:end]=True
                    high[start:start+n,8:end]=rng.random((n,end-8))>.15
                    low=high.copy()
                    low[start:start+n,8:end]|=rng.random((n,end-8))>.7
                    for mask in (high,low):
                        active=np.flatnonzero(mask[:,:8].sum(1)>=4)
                        columns=mask[active].sum(0)
                        xs=np.flatnonzero(columns>=max(2,round(len(active)*.3)))
                        expected=(None,'detached_tail') if len(xs)>1 and np.diff(xs).max()>2*len(active) else _fill_geometry(columns,len(active))
                        self.assertEqual(anchored_band_fraction(mask),expected)
                    endpoints=[];reason=None
                    for mask,quorum in ((high,1),(low,2)):
                        active=np.flatnonzero(mask[:,:8].sum(1)>=4)
                        xs=np.flatnonzero(mask[active].sum(0)>=quorum)
                        e=int(xs[-1])+1
                        if len(xs)/e<.35:reason='sparse_endpoint';break
                        if len(xs)>1 and np.diff(xs).max()>h:reason='detached_tail';break
                        endpoints.append(e)
                    if reason:expected=(None,reason)
                    elif abs(endpoints[0]-endpoints[1])>1:expected=(None,'endpoint_disagreement')
                    else:expected=(min(endpoints)/w,'candidate')
                    self.assertEqual(paired_endpoint_fraction(high,low),expected)
