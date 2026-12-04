"""Exact mask caching and neutral-colour diagnostic isolation."""
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
from vital_digits import recognise_vital_gray,recognise_vital_pair,neutral_vital_evidence,_native_mask_pair,LOOKUP
from test_vital_digits import sample
from test_vital_miss_evidence import CASES,gray_for

class VitalMaskCacheTests(unittest.TestCase):
    def setUp(self):
        _native_mask_pair.cache_clear()
        self.addCleanup(_native_mask_pair.cache_clear)

    def test_brightness_variation_reuses_only_exact_masks_and_rechecks_fill(self):
        expected,fraction,rgb=sample(2)
        gray=rgb[:,:,0]
        brighter=np.where(gray==0,5,gray+np.uint8(4)).astype(np.uint8)
        self.assertEqual(recognise_vital_gray(gray,fraction),expected)
        self.assertEqual(recognise_vital_gray(brighter,fraction),expected)
        self.assertIsNone(recognise_vital_gray(brighter,.3))
        info=_native_mask_pair.cache_info()
        self.assertEqual((info.misses,info.hits),(1,2))
        damaged=gray.copy();damaged[0,50]=255
        self.assertIsNone(recognise_vital_gray(damaged,fraction))
        self.assertEqual(_native_mask_pair.cache_info().misses,2)

    def test_explicit_tables_cannot_poison_verified_cache(self):
        expected,fraction,rgb=sample(0)
        gray=rgb[:,:,0]
        self.assertEqual(recognise_vital_gray(gray,fraction),expected)
        self.assertIsNone(recognise_vital_gray(gray,fraction,{140:{},175:{}}))
        self.assertEqual(recognise_vital_gray(gray,fraction),expected)
        self.assertEqual(_native_mask_pair.cache_info().misses,1)

    def test_cache_bounded_and_matches_uncached_original(self):
        rng=np.random.default_rng(6345)
        for i in range(150):
            expected,fraction,rgb=sample(i%6)
            gray=rgb[:,:,0].copy()
            if i>=6:gray[0,:]=rng.choice([0,140,175],100)
            self.assertEqual(recognise_vital_gray(gray,fraction),
                             recognise_vital_gray(gray,fraction,LOOKUP))
        self.assertLessEqual(_native_mask_pair.cache_info().currsize,128)

    def test_neutral_comparison_recovers_synthetic_coloured_background_only(self):
        expected,fraction,rgb=sample(0)
        # Bright coloured fill obscures native luminance at both thresholds.
        # Keep exact white foreground pixels unchanged.
        coloured=rgb.copy();coloured[rgb[:,:,0]==0]=(255,200,20)
        gray=np.asarray(Image.fromarray(coloured).convert('L'))
        self.assertIsNone(recognise_vital_pair(coloured,fraction,gray=gray))
        result=neutral_vital_evidence(coloured,gray,fraction)
        self.assertEqual(result['reason'],'candidate')
        self.assertEqual(result['candidate'],list(expected))
        self.assertEqual(neutral_vital_evidence(coloured,gray,.5)['reason'],'fill_mismatch')
        self.assertIsNone(recognise_vital_pair(coloured,fraction,gray=gray))

    def test_uploaded_screenshot_still_abstains_without_native_witness(self):
        for _,_,data in CASES:
            gray=gray_for(data);rgb=np.repeat(gray[:,:,None],3,axis=2)
            self.assertIsNone(recognise_vital_gray(gray,1.))
            self.assertIsNone(neutral_vital_evidence(rgb,gray,1.)['candidate'])
