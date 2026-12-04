"""Pixel-exact legacy hue policy, including alternate OCR thresholds."""
import unittest
from unittest.mock import patch
import numpy as np
from tracker import colour_masks,colour_mask_for,rows_of,mask,LEGACY_COLOUR_KINDS


def original(rgb,threshold=140,contrast=75):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return {
        'xp': (np.minimum(r,b)>threshold)&(np.minimum(r,b)-g>contrast),
        'adena': (np.minimum(r,g)>threshold)&(np.minimum(r,g)-b>contrast),
        'item': (g>threshold)&(g-np.maximum(r,b)>contrast),
        'consumable': (b>threshold)&(g>threshold-50)&(np.minimum(g,b)-r>contrast)&(b-g>15),
    }


class LegacyColourEfficiencyTests(unittest.TestCase):
    def test_exact_mask_parity_for_all_legacy_ocr_passes(self):
        rng=np.random.default_rng(6346)
        for dtype in (np.uint8,np.int16,np.float32):
            row=rng.integers(0,256,(32,345,3),dtype=np.uint8).astype(dtype)
            for sample in (row,row[:,::-1],row[:,::2]):
                for threshold,contrast in ((140,75),(115,60),(165,95),(110,72),(170,110)):
                    expected=original(sample,threshold,contrast)
                    actual=colour_masks(sample,threshold,contrast)
                    self.assertEqual(tuple(actual),LEGACY_COLOUR_KINDS)
                    for kind in LEGACY_COLOUR_KINDS:
                        np.testing.assert_array_equal(actual[kind],expected[kind])
                        np.testing.assert_array_equal(colour_mask_for(sample,kind,threshold,contrast),expected[kind])

    def test_capture_union_retains_original_pixels_and_partial_row_handling(self):
        rng=np.random.default_rng(6347)
        rgb=rng.integers(0,256,(113,345,3),dtype=np.uint8)
        for sample in (rgb,rgb[:,::-1],rgb[:3]):
            r,g,b=np.moveaxis(sample.astype(np.int16),-1,0)
            expected=(r>145)&(g>125)&(r-b>15)&(g-b>10)
            np.testing.assert_array_equal(mask(sample),expected)
            for coloured in original(sample).values():expected |= coloured
            for pitch in (12,16,20):
                n=len(expected)//pitch
                np.testing.assert_array_equal(rows_of(sample,pitch),expected[:n*pitch].reshape(n,pitch,expected.shape[1]))

    def test_isolated_mask_only_evaluates_requested_category(self):
        from tracker import _colour_mask_channels
        rgb=np.zeros((16,100,3),np.uint8)
        with patch('tracker._colour_mask_channels',wraps=_colour_mask_channels) as read:
            colour_mask_for(rgb,'adena',115,60)
            read.assert_called_once()
            self.assertEqual(read.call_args.args[3:],('adena',115,60))

    def test_benchmark_reports_parity_and_separate_mask_timings(self):
        from benchmark_recognition import legacy_colour_benchmark
        report=legacy_colour_benchmark(1)
        self.assertEqual(tuple(report['profiles']),LEGACY_COLOUR_KINDS)
        for stats in report['profiles'].values():
            self.assertTrue(stats['identical'])
            self.assertEqual(stats['cases'],160)
            self.assertGreaterEqual(stats['original_ms_per_mask'],0)
            self.assertGreaterEqual(stats['isolated_ms_per_mask'],0)
