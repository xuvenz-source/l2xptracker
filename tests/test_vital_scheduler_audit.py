"""Scheduler instrumentation must not change vital display or retry policy."""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from leveling import binding_for
from session_pause import PauseGate
from test_v06 import TARGET
from vital_monitor import VitalMonitor,SCHEDULER_COUNTS
from vitals import vital_signature


class VitalSchedulerAuditTests(unittest.TestCase):
    def setup_monitor(self):
        m=VitalMonitor()
        a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{
            'hp':dict(left=0,top=1,width=100,height=10),
            'mp':dict(left=0,top=13,width=100,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid)
        m.key=key;m.capture_busy=True
        return m,a,config,key

    def test_frame_counts_native_and_unresolved_are_separate_from_fill(self):
        m,a,config,key=self.setup_monitor()
        rgb=np.zeros((24,100,3),np.uint8)
        rgb[1:11,:50]=(180,20,20)
        with patch('vital_monitor.threading.Thread'),patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.recognise_vital_pair',side_effect=[(50,100),None]):
            for stamp in (10,11):
                m.frames.put((key,stamp,rgb.copy() if stamp==10 else np.where(rgb>0,rgb+1,rgb)))
                values=m.tick(a,config,1,stamp)
                self.assertEqual(values['hp'][1],'50/100 - 50%' if stamp==10 else '— - ~50%')
        report=m.scheduler_report()
        self.assertEqual(report['bars']['hp']['native_frames'],1)
        self.assertEqual(report['bars']['hp']['unresolved_frames'],1)
        self.assertEqual(report['bars']['mp']['missing_fill_frames'],2)
        self.assertEqual(report['bars']['hp']['ocr_started'],1)
        self.assertEqual(report['latest_gates'],{'hp':'submitted'})
        self.assertEqual(report['workers_in_flight'],['hp'])
        self.assertEqual(set(report['bars']['hp']),set(SCHEDULER_COUNTS))
        report['bars']['hp']['native_frames']=999
        report['latest_gates'].clear()
        self.assertEqual(m.scheduler_report()['bars']['hp']['native_frames'],1)
        self.assertEqual(m.scheduler_report()['latest_gates'],{'hp':'submitted'})

    def test_worker_gate_outcomes_and_invalidation(self):
        m,a,config,key=self.setup_monitor()
        crop=np.zeros((12,100,3),np.uint8)
        sig=vital_signature(crop)
        def tick(now):
            m.latest={'hp':(now,crop,.5,sig)}
            m.sample=(now,{'hp':.5})
            return m.tick(a,config,1,now)['hp'][1]
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.tahoma_active',return_value=False):
            self.assertEqual(tick(10),'— - ~50%')
            self.assertEqual(tick(10.2),'— - ~50%')
            self.assertEqual(m.scheduler_report()['latest_gates']['hp'],'worker_busy')
            m.numbers.put((key,10,'hp',sig,.5,None))
            tick(10.3)
            self.assertEqual(m.scheduler_report()['latest_gates']['hp'],'failure_backoff')
            tick(11.1)
            self.assertEqual(m.scheduler_report()['latest_gates']['hp'],'submitted')
            m.numbers.put((key,11.1,'hp',sig,.5,(50,100)))
            self.assertEqual(tick(11.3),'50/100 - 50%')
            self.assertEqual(m.scheduler_report()['latest_gates']['hp'],'cached_verified')
            self.assertEqual(worker.call_count,2)
            a.pause_gate.set_focus_policy(True)
            m.numbers.put((key,11.3,'hp',sig,.5,(50,100)))
            m.tick(a,config,1,11.4)
        report=m.scheduler_report()
        for name,expected in [('ocr_started',2),('ocr_failed',1),('ocr_verified',1),('ocr_stale',1)]:
            self.assertEqual(report['bars']['hp'][name],expected)
        self.assertFalse(report['latest_gates'])
        self.assertFalse(report['workers_in_flight'])
        self.assertFalse(m.cache['hp'])

    def test_failed_thread_start_rate_limit_and_conflict(self):
        m,a,config,key=self.setup_monitor()
        crop=np.zeros((12,100,3),np.uint8);sig=vital_signature(crop)
        def tick(now):
            m.latest={'mp':(now,crop,.5,sig)}
            m.sample=(now,{'mp':.5})
            return m.tick(a,config,1,now)['mp'][1]
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.diagnostic'),patch('vital_monitor.tahoma_active',return_value=False):
            worker.return_value.start.side_effect=RuntimeError('unavailable')
            tick(10)
            self.assertEqual(m.scheduler_report()['latest_gates']['mp'],'start_failed')
            tick(10.1)
            self.assertEqual(m.scheduler_report()['latest_gates']['mp'],'rate_limit')
            m.remember('mp',sig,(50,100));m.remember('mp',sig,(51,100))
            self.assertEqual(tick(11),'— - ~50%')
            self.assertEqual(m.scheduler_report()['latest_gates']['mp'],'signature_conflict')
            self.assertEqual(worker.call_count,1)
        report=m.scheduler_report()
        self.assertEqual(report['bars']['mp']['ocr_start_failed'],1)
        self.assertEqual(report['bars']['mp']['ocr_started'],0)
        self.assertFalse(report['workers_in_flight'])

    def test_display_provenance_distinguishes_worker_gate_and_actual_value(self):
        from vital_monitor import DISPLAY_SOURCES
        m,a,config,key=self.setup_monitor()
        crop=np.zeros((12,100,3),np.uint8);sig=vital_signature(crop)
        m.next_capture=100;m.sample=(10,{'hp':.5,'mp':None})
        m.latest={'hp':(10,crop,.5,sig)};m.ocr_busy={'hp'}
        m.native={'hp':(50,100)}
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.tahoma_active',return_value=True):
            self.assertEqual(m.tick(a,config,1,10)['hp'][1],'50/100 - 50%')
            report=m.scheduler_report()
            self.assertEqual(report['latest_gates']['hp'],'worker_busy')
            self.assertEqual(report['latest_display_sources'],{'hp':'native','mp':'missing_fill'})
            m.native.clear();m.remember('hp',sig,(50,100))
            self.assertEqual(m.tick(a,config,1,10.1)['hp'][1],'50/100 - 50%')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'ocr_cache')
            m.cache['hp'].clear();m.provisional={'hp':(50,100)}
            self.assertEqual(m.tick(a,config,1,10.2)['hp'][1],'~50/100 - ~50%')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'provisional')
            m.provisional.clear()
            self.assertEqual(m.tick(a,config,1,10.3)['hp'][1],'— - ~50%')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'fill_only')
            self.assertEqual(m.tick(a,config,1,12)['hp'][1],'— - —')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'stale_capture')
            a.running=False
            m.tick(a,config,1,12.1)
            self.assertEqual(m.scheduler_report()['latest_display_sources'],{'hp':'inactive','mp':'inactive'})
            worker.assert_not_called()
        self.assertIn('no_capture',DISPLAY_SOURCES)
        report=m.scheduler_report()
        report['latest_display_sources'].clear()
        self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'inactive')

    def test_capture_lifecycle_counts_and_detached_report(self):
        from vital_monitor import CAPTURE_COUNTS
        m,a,config,key=self.setup_monitor()
        rgb=np.zeros((24,100,3),np.uint8);rgb[1:11,:50]=(180,20,20)
        m.next_capture=100
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.recognise_vital_pair',return_value=(50,100)),patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.diagnostic'):
            m.frames.put(((0,*key[1:]),9,rgb))
            m.frames.put((key,10,rgb))
            m.tick(a,config,1,10)
            m.frames.put((key,10.25,None))
            m.tick(a,config,1,10.25)
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'no_capture')
            m.next_capture=0
            worker.return_value.start.side_effect=RuntimeError('unavailable')
            m.tick(a,config,1,11)
            self.assertFalse(m.scheduler_report()['capture_in_flight'])
            worker.return_value.start.side_effect=None
            m.tick(a,config,1,12)
            self.assertTrue(m.scheduler_report()['capture_in_flight'])
        report=m.scheduler_report()
        self.assertEqual(set(report['capture']),set(CAPTURE_COUNTS))
        self.assertEqual(report['capture'],dict.fromkeys(CAPTURE_COUNTS,1))
        report['capture']['accepted']=999
        self.assertEqual(m.scheduler_report()['capture']['accepted'],1)
