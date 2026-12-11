import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import numpy as np
from window_capture import RegionFrame
from window_capture_test import TrialController,capture_trial,eligible,observation_state


class CaptureTrialTests(unittest.TestCase):
    def test_eligibility_rejects_pending_operations(self):
        app=SimpleNamespace(running=False,pending=0,selecting=False,closing=False)
        self.assertTrue(eligible(app))
        for key in ('running','pending','selecting','closing','update_busy',
                    'diagnostic_export_busy','reset_request'):
            setattr(app,key,True)
            self.assertFalse(eligible(app))
            setattr(app,key,False)

    def test_eligibility_rejects_backup_and_artwork_install(self):
        app=SimpleNamespace(item_library_page=SimpleNamespace(installing=True))
        self.assertFalse(eligible(app))
        app.item_library_page.installing=False
        app.archive_backup_lock=threading.Lock()
        with app.archive_backup_lock:self.assertFalse(eligible(app))
        self.assertTrue(eligible(app))

    def test_panel_handles_absent_component_and_completed_trial(self):
        import tkinter as tk
        from window_capture_test_ui import CaptureTestPanel
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No desktop display')
        try:
            root.withdraw()
            with patch('window_capture_test_ui.dependency_available',return_value=False):
                absent=CaptureTestPanel(root,SimpleNamespace(root=root))
                self.assertTrue(absent.start_button.instate(['disabled']))
                self.assertIn('not installed',absent.status.get())
            with patch('window_capture_test_ui.dependency_available',return_value=True):
                panel=CaptureTestPanel(root,SimpleNamespace(root=root))
                panel.controller=Mock(busy=False,failed_stop=False)
                panel.controller.poll.return_value=(None,dict(counts={'background_obstructed_changed':1},
                    source={},error=None,cancelled=False))
                panel.poll()
                self.assertIn('not yet verified',panel.status.get())
                self.assertTrue(panel.stop_button.instate(['disabled']))
                self.assertFalse(panel.start_button.instate(['disabled']))
                self.assertFalse(panel.copy_button.instate(['disabled']))
                panel.copy_results()
                import json
                copied=json.loads(root.clipboard_get())
                self.assertEqual(copied['counts'],{'background_obstructed_changed':1})
        finally:root.destroy()

    def test_trial_counts_changed_regions_without_crossing_generation(self):
        api=Mock();api.foreground.return_value=99
        api.usable.return_value=True;api.pid.return_value=42
        api.geometry.return_value=(10,20,100,80);api.region_clear.return_value=False
        target=SimpleNamespace(hwnd=7,pid=42,width=100,height=80)
        source=Mock();source.buffer.closed=False;source.buffer.report.return_value={'accepted':3}
        a=np.ones((2,3,3),np.uint8);b=a.copy();b[0,0]=2
        source.read.side_effect=[RegionFrame(1,0.,1,{'chat':a},0),
                                 RegionFrame(2,.1,2,{'chat':b},0),
                                 RegionFrame(4,.2,4,{'chat':a},1)]
        halt=threading.Event();clock=[0.]
        def wait(_):
            clock[0]+=.1
            if clock[0]>.25:halt.set()
        report=capture_trial(api,target,dict(left=0,top=0,width=4,height=5),halt,Mock(),
                             source_factory=Mock(return_value=source),clock=lambda:clock[0],wait=wait)
        self.assertEqual(report['counts'],dict(background_obstructed_fresh=3,superseded=1,
                         background_obstructed_changed=1,continuity_changes=1))
        self.assertTrue(report['cancelled'])
        self.assertIsNone(report['error'])
        source.start.assert_called_once_with();source.stop.assert_called_once_with()

    def test_observation_state_distinguishes_overlap_focus_and_unavailable(self):
        api=Mock();api.usable.return_value=True;api.pid.return_value=42
        api.geometry.return_value=(10,20,100,80)
        target=SimpleNamespace(hwnd=7,pid=42,width=100,height=80)
        region=dict(left=1,top=2,width=4,height=5)
        api.foreground.return_value=7;api.region_clear.return_value=True
        self.assertEqual(observation_state(api,target,region),'focused')
        api.region_clear.assert_called_with(7,dict(left=11,top=22,width=4,height=5))
        api.foreground.return_value=99
        self.assertEqual(observation_state(api,target,region),'background_visible')
        api.region_clear.return_value=False
        self.assertEqual(observation_state(api,target,region),'background_obstructed')
        api.foreground.side_effect=[7,99]
        self.assertEqual(observation_state(api,target,region),'uncertain')
        api.usable.return_value=False
        self.assertEqual(observation_state(api,target,region),'unavailable')

    def test_changed_content_across_context_transition_is_not_overlap_evidence(self):
        source=Mock();source.buffer.closed=False;source.buffer.report.return_value={}
        a=np.ones((2,3,3),np.uint8);b=a+1;c=b+1
        source.read.side_effect=[RegionFrame(1,0.,1,{'chat':a},0),
                                 RegionFrame(2,.1,2,{'chat':b},0),
                                 RegionFrame(3,.2,3,{'chat':c},0)]
        halt=threading.Event();clock=[0.]
        def wait(_):
            clock[0]+=.1
            if clock[0]>.25:halt.set()
        with patch('window_capture_test.observation_state',side_effect=
                    ['focused','focused']+['background_obstructed']*4):
            result=capture_trial(Mock(),Mock(),{},halt,Mock(),
                source_factory=Mock(return_value=source),clock=lambda:clock[0],wait=wait)
        self.assertEqual(result['counts'],dict(focused_fresh=1,
            background_obstructed_fresh=2,background_obstructed_changed=1,
            context_changes=1,superseded=0))

    def test_trial_failure_still_stops_and_redacts_native_error(self):
        source=Mock();source.start.side_effect=RuntimeError('private title')
        source.buffer.report.return_value={}
        report=capture_trial(Mock(),Mock(),{},threading.Event(),Mock(),
                             source_factory=Mock(return_value=source))
        self.assertEqual(report['error'],'capture_failed')
        self.assertNotIn('private',str(report))
        source.stop.assert_called_once_with()

    def test_controller_keeps_latest_progress_and_blocks_duplicate_start(self):
        entered=threading.Event()
        def runner(api,target,region,halt,publish):
            publish({'focused_fresh':1},19)
            publish({'focused_fresh':2},18)
            entered.set()
            halt.wait(2)
            return dict(counts={},source={},error=None,cancelled=halt.is_set())
        controller=TrialController(runner=runner)
        controller.start(Mock(),Mock(),{})
        try:
            self.assertTrue(entered.wait(2))
            self.assertTrue(controller.busy)
            with self.assertRaises(RuntimeError):controller.start(Mock(),Mock(),{})
            progress,result=controller.poll()
            self.assertEqual(progress,({'focused_fresh':2},18))
            self.assertIsNone(result)
        finally:
            controller.cancel()
            controller.thread.join(2)
        _,result=controller.poll()
        self.assertFalse(controller.busy)
        self.assertTrue(result['cancelled'])

    def test_native_stop_failure_latches_repeat_trials(self):
        controller=TrialController(runner=lambda *_:dict(error='stop_failed'))
        controller.start(Mock(),Mock(),{})
        controller.thread.join(2)
        controller.poll()
        self.assertFalse(controller.busy)
        self.assertTrue(controller.failed_stop)
        with self.assertRaises(RuntimeError):controller.start(Mock(),Mock(),{})

    def test_tracker_guards_start_rebind_close_and_update(self):
        from tracker import App
        from update_ui import UpdateUI
        a=App.__new__(App);a.root=Mock()
        a.capture_test_panel=Mock(busy=True)
        with patch('tracker.messagebox.showinfo'):
            a.start();a.select()
            self.assertFalse(a.close())
        a.capture_test_panel.cancel.assert_called_once_with()
        update=UpdateUI.__new__(UpdateUI);update.app=a
        self.assertFalse(update.idle())


if __name__=='__main__':unittest.main()
