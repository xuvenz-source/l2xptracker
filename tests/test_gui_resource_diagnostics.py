"""Opt-in native GUI object telemetry, separate from memory bytes."""
import unittest
from unittest.mock import Mock,patch
from resource_monitor import ResourceMonitor,GUI_RESOURCE_COLUMNS
from performance_stats import PerformanceStats
from status_telemetry import gui_resources
from evidence_snapshot import summarize_samples

class GuiResourceDiagnosticsTests(unittest.TestCase):
    def test_non_windows_and_unavailable_api_abstain(self):
        with patch('status_telemetry.os.name','posix'),patch('status_telemetry._gui_api') as load:
            self.assertEqual(gui_resources(),(None,None));load.assert_not_called()
        with patch('status_telemetry.os.name','nt'),patch('status_telemetry._gui_api',side_effect=OSError('unavailable')):
            self.assertEqual(gui_resources(),(None,None))

    def test_native_counts_are_local_and_zero_with_error_is_unknown(self):
        kernel,user=Mock(),Mock()
        kernel.GetCurrentProcess.return_value=100
        user.GetGuiResources.side_effect=[0,42,0,0]
        # Use create=True so this test can also run on non-Windows hosts.
        with patch('status_telemetry.os.name','nt'),patch('status_telemetry._gui_api',return_value=(kernel,user)),patch('status_telemetry.c.set_last_error',create=True) as clear,patch('status_telemetry.c.get_last_error',side_effect=[5,0,8],create=True):
            self.assertEqual(gui_resources(),(None,42))
            self.assertEqual(gui_resources(),(0,None))
        self.assertEqual(clear.call_count,4)
        self.assertEqual([c.args for c in user.GetGuiResources.call_args_list],[(100,0),(100,1)]*2)

    def test_only_valid_opt_in_intervals_sample_gui_objects(self):
        m=ResourceMonitor();stats=PerformanceStats()
        gui=Mock(side_effect=[(10,20),(15,None),OSError('missing'),(True,25)])
        def poll(w,c):
            return m.poll(stats,{},wall=w,cpu=c,memory=lambda:100,stamp=str(w),gui=gui)
        poll(0,0);gui.assert_not_called()
        m.enable(True);poll(1,0);poll(1.25,0);gui.assert_not_called()
        self.assertEqual(poll(1.5,.05)['gui_objects'],[10,20])
        self.assertEqual(poll(2,.1)['gui_objects'],[15,None])
        self.assertEqual(poll(2.5,.15)['gui_objects'],[None,None])
        self.assertEqual(poll(3,.2)['gui_objects'],[None,25])
        self.assertEqual(gui.call_count,4)
        report=m.report()
        self.assertEqual(report['gui_resource_columns'],list(GUI_RESOURCE_COLUMNS))
        gdi=report['gui_resource_summary']['gdi_objects']
        user=report['gui_resource_summary']['user_objects']
        self.assertEqual((gdi['valid_readings'],gdi['missing_readings'],gdi['net_change_count']),(2,2,5))
        self.assertEqual((user['valid_readings'],user['missing_readings'],user['net_change_count']),(2,2,5))
        self.assertEqual(gdi['max_count'],15)
        gdi['max_count']=999
        self.assertEqual(m.report()['gui_resource_summary']['gdi_objects']['max_count'],15)
        m.reset()
        self.assertEqual(m.report()['gui_resource_summary']['gdi_objects']['valid_readings'],0)

    def test_recent_summary_does_not_infer_old_or_invalid_handle_readings(self):
        base=dict(interval_ms=500,cpu_core_pct=10,ram_bytes=100)
        rows=[dict(base,at='old'),dict(base,at='one',gui_objects=[10,20]),
              dict(base,at='two',gui_objects=[18,None]),
              dict(base,at='three',gui_objects=[-1,25]),
              dict(base,at='bad interval',interval_ms=0,gui_objects=[999,999])]
        report=summarize_samples(rows)['gui_resource_summary']
        self.assertEqual(report['gdi_objects']['valid_readings'],2)
        self.assertEqual(report['gdi_objects']['missing_readings'],2)
        self.assertEqual(report['gdi_objects']['net_change_count'],8)
        self.assertEqual(report['user_objects']['max_count'],25)
        self.assertEqual(report['user_objects']['first_valid_at'],'one')
