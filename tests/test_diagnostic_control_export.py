"""Successful-only evidence must survive the actual diagnostic report export."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from diagnostic_ui import DiagnosticActions
from vital_monitor import VitalMonitor
from test_vital_digits import sample
from ornate_globe import glass_reflection_cache_summary


class DiagnosticControlExportTests(unittest.TestCase):
    def test_successful_only_vital_control_is_exported(self):
        m=VitalMonitor()
        pair,_,rgb=sample(0);gray=rgb[:,:,0].copy()
        bar=np.zeros((10,153,3),np.uint8);bar[:]=(180,20,20)
        m.record_fill_control('hp',bar,pair,1.,gray.shape,gray.tobytes(),10.)
        self.assertFalse(m.native_misses)
        self.assertFalse(m.missing_fill)
        self.assertTrue(m.fill_controls['hp'])
        app=SimpleNamespace(player=SimpleNamespace(vital_monitor=m))
        with patch('diagnostic_ui.tahoma_report',side_effect=lambda:{}),patch('status_telemetry.working_set',return_value=0):
            report=DiagnosticActions.build_tahoma_report(app,include_resources=False)
            self.assertEqual(report['vital_native_misses']['success_controls'],m.native_miss_report()['success_controls'])
            self.assertEqual(report['application_resources']['globe_glass_reflection_cache'],glass_reflection_cache_summary())
            self.assertNotIn('resource_monitor',report)
            m.clear_native_misses()
            report=DiagnosticActions.build_tahoma_report(app,include_resources=False)
            self.assertNotIn('vital_native_misses',report)
