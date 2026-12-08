"""Capture-side preprocessing parity; no skipped overlap or recognition votes."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_style import (CUSTOM_COLOURS,DEFAULT_COLOURS,aligned_rows,aligned_rgb_rows,
                        aligned_rows_reusing_baseline,palette_union,row_bounds)
from tracker import overlap
from performance_stats import PerformanceStats

class ChatBaselineReuseTests(unittest.TestCase):
    def test_aligned_rows_match_original_padding_and_clipping(self):
        rng=np.random.default_rng(6353)
        for h,w in ((0,345),(7,345),(88,345),(193,347),(216,0)):
            base=rng.integers(0,256,(h,w,3),dtype=np.uint8)
            for rgb in (base,base[:,:,::-1],base[:,::2]):
                for pitch in (16,17,19):
                    for phase in (0,pitch//2,pitch-2):
                        start,end=row_bounds(len(rgb),pitch,phase)
                        cropped=rgb[max(0,start):end]
                        if start<0:cropped=np.pad(cropped,((-start,0),(0,0),(0,0)))
                        n=len(cropped)//pitch
                        expected=palette_union(cropped,CUSTOM_COLOURS,25)[:n*pitch].reshape(n,pitch,rgb.shape[1])
                        rows=cropped[:n*pitch].reshape(n,pitch,rgb.shape[1],3)
                        actual,physical=aligned_rows(rgb,pitch,phase,CUSTOM_COLOURS)
                        np.testing.assert_array_equal(actual,expected)
                        np.testing.assert_array_equal(physical,rows)

    def test_exact_baseline_reuse_without_rebuilding_palette_union(self):
        base=np.zeros((99,345,3),np.uint8)
        for y in (5,23,40,57,74):
            base[y:y+4,20:55]=(255,255,0)
        for phase in (0,15):
            expected,rows=aligned_rows(base,17,phase,CUSTOM_COLOURS)
            context=(17,phase,tuple(CUSTOM_COLOURS.items()))
            with patch('chat_style.palette_union',side_effect=AssertionError('Redundant mask build')):
                masks,current,next_context,reused=aligned_rows_reusing_baseline(base.copy(),17,phase,CUSTOM_COLOURS,base,expected,context)
            self.assertTrue(reused);self.assertIs(masks,expected)
            self.assertEqual(context,next_context)
            np.testing.assert_array_equal(current,rows)
            self.assertEqual(overlap(expected,masks),overlap(expected,expected.copy()))
            np.testing.assert_array_equal(base,base.copy())

    def test_reject_changed_pixels_shape_dtype_lattice_palette_order_and_absent_baseline(self):
        base=np.zeros((99,345,3),np.uint8)
        base[5:9,20:55]=(255,255,0)
        masks,_=aligned_rows(base,17,0,CUSTOM_COLOURS)
        context=(17,0,tuple(CUSTOM_COLOURS.items()))
        changed=base.copy();changed[5,20,0]=254 # same likely foreground, different RGB
        for rgb,pitch,phase,colours,prior,old,ctx in (
                (changed,17,0,CUSTOM_COLOURS,base,masks,context),
                (base[:-1],17,0,CUSTOM_COLOURS,base,masks,context),
                (base.astype(np.int16),17,0,CUSTOM_COLOURS,base,masks,context),
                (base,16,0,CUSTOM_COLOURS,base,masks,context),
                (base,17,1,CUSTOM_COLOURS,base,masks,context),
                (base,17,0,DEFAULT_COLOURS,base,masks,context),
                (base,17,0,dict(reversed(list(CUSTOM_COLOURS.items()))),base,masks,context),
                (base,17,0,CUSTOM_COLOURS,None,masks,context),
                (base,17,0,CUSTOM_COLOURS,base,None,context)):
            expected,rows=aligned_rows(rgb,pitch,phase,colours)
            actual,physical,_,reused=aligned_rows_reusing_baseline(rgb,pitch,phase,colours,prior,old,ctx)
            self.assertFalse(reused)
            np.testing.assert_array_equal(actual,expected)
            np.testing.assert_array_equal(physical,rows)

    def test_sparse_stationary_masks_do_not_bypass_overlap_rejection(self):
        base=np.zeros((85,345,3),np.uint8)
        masks,_=aligned_rows(base,17,0,CUSTOM_COLOURS)
        actual,_,_,reused=aligned_rows_reusing_baseline(base.copy(),17,0,CUSTOM_COLOURS,base,masks,(17,0,tuple(CUSTOM_COLOURS.items())))
        self.assertTrue(reused)
        self.assertIsNone(overlap(masks,actual))

    def test_reuse_counter_is_detached_and_does_not_change_recognition_totals(self):
        stats=PerformanceStats()
        stats.record_chat_mask_frame(True);stats.record_chat_mask_frame(False);stats.record_chat_mask_frame(True)
        report=stats.report()
        self.assertEqual(report['chat_mask_reuse']['accepted_exact_baseline_reuses'],2)
        self.assertEqual(report['chat_mask_reuse']['accepted_configured_captures'],3)
        self.assertEqual(sum(report['recognition']['outcomes'].values()),0)
        report['chat_mask_reuse']['accepted_exact_baseline_reuses']=99
        self.assertEqual(stats.report()['chat_mask_reuse']['accepted_exact_baseline_reuses'],2)
