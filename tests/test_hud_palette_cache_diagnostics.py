"""New cache telemetry is aggregate-only and does not populate caches."""
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
from diagnostic_ui import DiagnosticActions
from chat_style import CUSTOM_COLOURS,pixel_masks,palette_union,_ownership_plan,_union_plan
from ornate_globe import _move_bar_layer,with_move_bar
from vital_globes import _paint_rectangles,globe_paint_rectangles

class CacheDiagnosticsTests(unittest.TestCase):
    def test_full_report_observes_new_caches_without_rendering_or_mask_work(self):
        caches=(_ownership_plan,_union_plan,_move_bar_layer,_paint_rectangles)
        for cache in caches:
            cache.cache_clear()
            self.addCleanup(cache.cache_clear)
        app=DiagnosticActions()
        with patch('diagnostic_ui.tahoma_report',return_value={}),patch('status_telemetry.working_set',return_value=None):
            first=app.build_tahoma_report(include_resources=False)['application_resources']
            self.assertEqual(first['globe_move_toolbar_cache']['entries'],0)
            self.assertEqual(first['classic_globe_paint_cache']['entries'],0)
            self.assertEqual(first['capture_palette_caches']['ownership']['entries'],0)
            rgb=np.zeros((16,100,3),np.uint8)
            pixel_masks(rgb,CUSTOM_COLOURS);palette_union(rgb,CUSTOM_COLOURS)
            with_move_bar(Image.new('RGBA',(84,84)),'hp')
            globe_paint_rectangles('mp',84,.31)
            # The mocked report returns a new dict each time to match the
            # real report; retain only the detached resource section.
            report=app.build_tahoma_report(include_resources=False)['application_resources']
            counters=[report['globe_move_toolbar_cache'],report['classic_globe_paint_cache'],*report['capture_palette_caches'].values()]
            for entry in counters:
                self.assertEqual(entry['entries'],1)
                self.assertEqual(set(entry),{'hits','misses','entries','capacity'})
            before=[cache.cache_info() for cache in caches]
            report['globe_move_toolbar_cache']['entries']=999
            fresh=app.build_tahoma_report(include_resources=False)['application_resources']
            self.assertEqual(fresh['globe_move_toolbar_cache']['entries'],1)
            self.assertEqual([cache.cache_info() for cache in caches],before)
