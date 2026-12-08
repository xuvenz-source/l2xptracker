import unittest
from unittest.mock import patch
import numpy as np
from chat_style import palette_union,pixel_masks,CUSTOM_COLOURS,DEFAULT_COLOURS,_union_plan
from diagnostic_ui import diagnostic_memory

class MaskPlanTests(unittest.TestCase):
    def test_union_matches_reference_for_palettes_and_tolerances(self):
        rng=np.random.default_rng(6334)
        rgb=rng.integers(0,256,(43,87,3),dtype=np.uint8)
        for palette in (CUSTOM_COLOURS,DEFAULT_COLOURS,
                        {'a':'#100501','b':'#222020','c':'#FF0000','d':'#111111'},
                        {'a':'#AFB0B1','b':'#AFB0B1','c':'#0F1011'}):
            frame=rgb.copy()
            for i,hexcode in enumerate(palette.values()):
                frame[i,:]=[int(hexcode[j:j+2],16) for j in (1,3,5)]
            for tol in (0,1,22,25,40,90,127,255):
                with self.subTest(palette=palette,tol=tol):
                    for image in (frame,frame[:,::-1],frame[::2,::2]):
                        expected=np.logical_or.reduce(list(pixel_masks(image,palette,tol).values()))
                        np.testing.assert_array_equal(palette_union(image,palette,tol),expected)

    def test_cached_plan_does_not_cache_pixels_or_stale_palette(self):
        _union_plan.cache_clear()
        palette={'item':'#00FF00'}
        rgb=np.zeros((5,6,3),np.uint8)
        self.assertFalse(palette_union(rgb,palette,25).any())
        rgb[1,1]=(0,255,0)
        self.assertEqual(palette_union(rgb,palette,25).sum(),1)
        palette['item']='#FFFF00'
        self.assertFalse(palette_union(rgb,palette,25).any())
        self.assertGreaterEqual(_union_plan.cache_info().hits,1)

class DiagnosticMemoryTests(unittest.TestCase):
    def test_records_endpoints_even_when_stage_fails(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        with patch('status_telemetry.working_set',side_effect=[100,200]),patch('status_telemetry.gui_resources',side_effect=[(10,50),(12,57)]),patch('diagnostic_ui.performance',stats),patch('diagnostic_ui.diagnostic') as log:
            with self.assertRaises(OSError):
                with diagnostic_memory('resource_export_dialog'):
                    raise OSError('fixture')
        log.assert_called_once_with('Diagnostic stage %s: working set before=%s after=%s bytes; GDI before=%s after=%s; USER before=%s after=%s','resource_export_dialog',100,200,10,12,50,57)
        self.assertEqual(stats.operation('resource_export_dialog')['errors'],1)

    def test_memory_failure_does_not_prevent_export(self):
        with patch('status_telemetry.working_set',side_effect=OSError('fixture')),patch('status_telemetry.gui_resources',side_effect=OSError('fixture')),patch('diagnostic_ui.diagnostic') as log:
            with diagnostic_memory('evidence_manual_export'):pass
        log.assert_called_once_with('Diagnostic stage %s: working set before=%s after=%s bytes; GDI before=%s after=%s; USER before=%s after=%s','evidence_manual_export',None,None,None,None,None,None)

    def test_invalid_handle_measurement_does_not_hide_independent_memory(self):
        with patch('status_telemetry.working_set',side_effect=[100,101]),patch(
                'status_telemetry.gui_resources',side_effect=[(True,-1),(None,0)]),patch('diagnostic_ui.diagnostic') as log:
            with diagnostic_memory('diagnostic_bundle_confirm'):pass
        self.assertEqual(log.call_args.args[2:],(100,101,None,None,None,0))
