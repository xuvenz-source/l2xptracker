"""Unavailable capture telemetry and conservative preflight parity."""
import threading,unittest
from unittest.mock import Mock,patch
import numpy as np
from window_focus import capture_client_region,capture_region,visible_capture_region
from vital_monitor import VitalMonitor,capture_vital_frame
from leveling import binding_for
from test_v06 import TARGET,REG,DESK

class VitalCapturePreflightTests(unittest.TestCase):
    def setUp(self):
        self.api=Mock()
        self.api.usable.return_value=True
        self.api.minimized.return_value=False
        self.api.pid.return_value=TARGET.pid
        self.api.foreground.return_value=TARGET.hwnd
        self.api.geometry.return_value=(100,100,TARGET.width,TARGET.height)
        self.api.region_clear.return_value=True
        self.gate=Mock()
        self.gate.lock=threading.Lock()
        self.gate.accepts_vital.return_value=True

    def test_split_checks_match_established_capture_policy(self):
        for focused,focus_only,clear in ((True,True,False),(True,False,True),
                                         (False,True,True),(False,False,False),(False,False,True)):
            with self.subTest(focused=focused,focus_only=focus_only,clear=clear):
                self.api.foreground.return_value=TARGET.hwnd if focused else 99
                self.api.region_clear.return_value=clear
                region,reason,is_focused=capture_client_region(self.api,TARGET,REG,focus_only)
                expected=(None,reason) if region is None else visible_capture_region(self.api,TARGET,region,DESK,is_focused)
                actual=capture_region(self.api,TARGET,REG,DESK,focus_only)
                self.assertEqual(actual,expected)
                self.assertEqual(actual[0] is not None,focused or (not focus_only and clear))

    def test_known_unavailable_client_never_opens_screen_context(self):
        scenarios=[
            (dict(usable=False,minimized=True),'minimised',False),
            (dict(usable=False,minimized=False),'window_unavailable',False),
            (dict(pid=999),'window_unavailable',False),
            (dict(foreground=999),'not_focused',True),
            (dict(geometry=None),'geometry_unavailable',False),
            (dict(geometry=(100,100,900,700)),'size_changed',False)]
        for overrides,reason,focus_only in scenarios:
            self.setUp()
            for name,value in overrides.items():getattr(self.api,name).return_value=value
            with self.subTest(reason=reason),patch('window_focus.Windows',return_value=self.api),patch('mss.mss') as screen:
                self.assertEqual(capture_vital_frame(TARGET,REG,self.gate,1,focus_only),(None,reason,True))
                screen.assert_not_called()
                self.gate.accepts_vital.assert_called_once_with(1)

    def test_screen_capture_preserves_pre_and_post_grab_validation(self):
        region=dict(left=110,top=600,width=350,height=180)
        with patch('window_focus.Windows',return_value=self.api),patch('mss.mss') as factory:
            screen=factory.return_value.__enter__.return_value
            screen.monitors=[DESK]
            screen.grab.return_value=np.array([[[11,22,33,255]]],np.uint8)
            rgb,reason,skipped=capture_vital_frame(TARGET,REG,self.gate,1,True)
            np.testing.assert_array_equal(rgb,np.array([[[33,22,11]]],np.uint8))
            self.assertIsNone(reason);self.assertFalse(skipped)
            screen.grab.assert_called_once_with(region)
            self.assertEqual(self.api.geometry.call_count,3)
            # Move after the grab; do not return the captured pixels.
            self.api.geometry.side_effect=[(100,100,1000,700),(100,100,1000,700),(101,100,1000,700)]
            self.assertEqual(capture_vital_frame(TARGET,REG,self.gate,1,True),
                             (None,'geometry_changed_during_capture',False))
            self.api.geometry.side_effect=None
            self.gate.accepts_vital.return_value=False
            self.assertEqual(capture_vital_frame(TARGET,REG,self.gate,1,True),(None,'policy_changed',False))

    def test_background_cover_and_capture_error_are_classified(self):
        self.api.foreground.return_value=99
        self.api.region_clear.return_value=False
        with patch('window_focus.Windows',return_value=self.api),patch('mss.mss') as factory:
            screen=factory.return_value.__enter__.return_value
            screen.monitors=[DESK]
            self.assertEqual(capture_vital_frame(TARGET,REG,self.gate,1,False),(None,'covered',True))
            factory.assert_not_called()
            screen.grab.assert_not_called()
            self.api.region_clear.return_value=True
            screen.grab.side_effect=RuntimeError('private diagnostic data')
            self.assertEqual(capture_vital_frame(TARGET,REG,self.gate,1,False),(None,'capture_error',False))

    def test_unavailable_reason_counts_are_bounded_detached_and_ignore_stale_results(self):
        m=VitalMonitor();app=Mock();app.target=TARGET;app.running=True;app.selecting=False
        app.run_id=1;app.ocr_evidence=None
        app.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid)
        m.key=key;m.next_capture=100
        m.frames.put((key,10,None,'minimised',True))
        m.frames.put((key,11,None,'private unknown reason',False))
        m.frames.put((key,12,None))
        m.frames.put(((0,*key[1:]),13,None,'covered',True))
        m.tick(app,config,1,13)
        report=m.scheduler_report()
        self.assertEqual(report['capture']['unavailable'],3)
        self.assertEqual(report['capture']['stale'],1)
        self.assertEqual(report['capture_preflight_skips'],1)
        self.assertEqual(sum(report['capture_unavailable_reasons'].values()),3)
        self.assertEqual(report['capture_unavailable_reasons']['minimised'],1)
        self.assertEqual(report['capture_unavailable_reasons']['other'],1)
        self.assertEqual(report['capture_unavailable_reasons']['unspecified'],1)
        self.assertEqual(report['capture_unavailable_reasons']['covered'],0)
        report['capture_unavailable_reasons']['minimised']=999
        self.assertEqual(m.scheduler_report()['capture_unavailable_reasons']['minimised'],1)

    def test_background_preflight_clear_never_bypasses_full_validation(self):
        self.api.foreground.return_value=99
        for clear_sequence,expected,grabs in (([True,False],'covered',0),
                                               ([True,True,False],'covered',1),
                                               ([True,True,True],None,1)):
            with self.subTest(clear_sequence=clear_sequence),patch('window_focus.Windows',return_value=self.api),patch('mss.mss') as factory:
                self.api.region_clear.side_effect=clear_sequence
                screen=factory.return_value.__enter__.return_value
                screen.monitors=[DESK]
                screen.grab.return_value=np.array([[[11,22,33,255]]],np.uint8)
                rgb,reason,skipped=capture_vital_frame(TARGET,REG,self.gate,1,False)
                self.assertEqual(reason,expected)
                self.assertFalse(skipped)
                self.assertEqual(screen.grab.call_count,grabs)
                self.assertEqual(rgb is not None,expected is None)
                factory.assert_called_once()
        self.api.region_clear.side_effect=None
        self.api.region_clear.return_value=False
        self.api.foreground.return_value=TARGET.hwnd
        self.api.region_clear.reset_mock()
        with patch('window_focus.Windows',return_value=self.api),patch('mss.mss') as factory:
            screen=factory.return_value.__enter__.return_value
            screen.monitors=[DESK]
            screen.grab.return_value=np.array([[[11,22,33,255]]],np.uint8)
            rgb,reason,skipped=capture_vital_frame(TARGET,REG,self.gate,1,False)
            self.assertIsNotNone(rgb)
            self.assertIsNone(reason)
            self.assertFalse(skipped)
            self.api.region_clear.assert_not_called()

    def test_capture_worker_cost_attribution_is_bounded_detached_and_excludes_missing_timings(self):
        m=VitalMonitor();app=Mock();app.target=TARGET;app.running=True;app.selecting=False
        app.run_id=1;app.ocr_evidence=None
        app.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid)
        m.key=key;m.next_capture=100
        rows=[
            (key,10,None,'covered',True,.004,.001),
            (key,11,None,'covered',True,.006,.003),
            (key,12,None,'covered',False,.020,.005),
            (key,13,None,'private title',False,.010,.002),
            (key,14,None,'covered',True,float('nan'),.002),
            (key,15,None,'covered',True,.010,-.001),
            (key,16,None,'covered',True),
            (key,17,np.zeros((1,1,3),np.uint8),None,False,.008,.004),
            ((0,*key[1:]),18,None,'covered',True,.030,.010),
        ]
        for row in rows:m.frames.put(row)
        m.tick(app,config,1,18)
        report=m.scheduler_report()
        costs=report['capture_worker_cost']['categories']
        self.assertEqual(set(costs),{'preflight_covered','unavailable_covered','unavailable_other','accepted','stale'})
        self.assertEqual(costs['preflight_covered'],dict(samples=2,total_wall_ms=10.,total_thread_cpu_ms=4.,
                                                      mean_wall_ms=5.,mean_thread_cpu_ms=2.,max_wall_ms=6.))
        self.assertEqual(costs['unavailable_covered']['total_wall_ms'],20.)
        self.assertEqual(costs['accepted']['samples'],1)
        self.assertEqual(costs['stale']['total_thread_cpu_ms'],10.)
        self.assertEqual(report['capture_preflight_skips'],5)
        self.assertEqual(report['capture']['unavailable'],7)
        self.assertEqual(report['capture']['stale'],1)
        costs['preflight_covered']['samples']=99
        self.assertEqual(m.capture_cost_report()['categories']['preflight_covered']['samples'],2)

    def test_capture_worker_measures_result_before_ui_queue_drain(self):
        m=VitalMonitor();app=Mock();app.target=TARGET;app.running=True;app.selecting=False
        app.run_id=1;app.ocr_evidence=None
        app.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':REG,'bars':{}}}
        with patch('vital_monitor.threading.Thread') as worker,patch(
                'vital_monitor.capture_vital_frame',return_value=(None,'covered',True)),patch(
                'vital_monitor.time.perf_counter',side_effect=[1.,1.006]),patch(
                'vital_monitor.time.thread_time',side_effect=[2.,2.002]):
            m.tick(app,config,1,10)
            worker.call_args.kwargs['target']()
        self.assertEqual(m.capture_cost_report()['categories'],{})
        m.next_capture=100
        m.tick(app,config,1,11)
        self.assertEqual(m.capture_cost_report()['categories']['preflight_covered'],
                         dict(samples=1,total_wall_ms=6.,total_thread_cpu_ms=2.,
                              mean_wall_ms=6.,mean_thread_cpu_ms=2.,max_wall_ms=6.))
