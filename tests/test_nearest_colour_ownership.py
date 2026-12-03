"""Exact ownership parity against the original stack/argmin implementation."""
import unittest
import numpy as np
from chat_style import pixel_masks,_reference_masks,_ownership_plan,CUSTOM_COLOURS,DEFAULT_COLOURS

class NearestOwnershipTests(unittest.TestCase):
    def assert_masks(self,rgb,palette,tol):
        expected=_reference_masks(rgb,palette,tol);actual=pixel_masks(rgb,palette,tol)
        self.assertEqual(list(actual),list(expected))
        for key in expected:
            self.assertEqual(actual[key].dtype,np.dtype(bool))
            np.testing.assert_array_equal(actual[key],expected[key])

    def test_random_near_targets_and_strided_images(self):
        rng=np.random.default_rng(6336)
        for palette in (CUSTOM_COLOURS,DEFAULT_COLOURS,
                        {'a':'#808080','b':'#828282','c':'#808080','d':'#63001D'},
                        {'a':'#000000','b':'#FFFFFF','c':'#AFB0B1','d':'#AFAEAD'},
                        {'a':'#FF00FF','b':'#FF0000','c':'#00FFFF','d':'#F0F0F0'}):
            targets=np.array([[int(c[j:j+2],16) for j in (1,3,5)] for c in palette.values()],np.int16)
            near=targets[rng.integers(0,len(targets),(39,81))]
            near=np.clip(near+rng.integers(-70,71,near.shape),0,255).astype(np.uint8)
            random=rng.integers(0,256,(39,81,3),dtype=np.uint8)
            for image in (near,random,near[::-2,::2],random[:,::-1],near[:0]):
                for tolerance in (0,1,22,25,30,40,55,90,127,255):
                    with self.subTest(palette=palette,shape=image.shape,tolerance=tolerance):
                        self.assert_masks(image,palette,tolerance)

    def test_ties_preserve_palette_order_and_shared_groups(self):
        rgb=np.array([[[129,129,129],[128,128,128],[130,130,130],[0,0,0]]],np.uint8)
        first={'a':'#808080','alias':'#808080','b':'#828282'}
        second={'b':'#828282','a':'#808080','alias':'#808080'}
        for palette,winner in ((first,('a','alias')),(second,('b',))):
            masks=pixel_masks(rgb,palette,2)
            self.assertTrue(masks[winner][0,0])
            self.assertFalse(any(m[0,3] for m in masks.values()))
            self.assert_masks(rgb,palette,2)

    def test_cached_plan_retains_no_pixels_and_respects_reordering(self):
        _ownership_plan.cache_clear()
        palette={'a':'#FF00FF','b':'#00FF00'}
        rgb=np.zeros((4,5,3),np.uint8)
        self.assert_masks(rgb,palette,40)
        rgb[1,2]=(0,255,0)
        self.assertTrue(pixel_masks(rgb,palette)[('b',)][1,2])
        palette['b']='#FFFF00'
        self.assertFalse(pixel_masks(rgb,palette)[('b',)][1,2])
        self.assert_masks(rgb,palette,40)
        self.assertGreaterEqual(_ownership_plan.cache_info().hits,1)

    def test_non_uint8_and_nonstandard_tolerance_preserve_reference(self):
        rgb=np.array([[[260,0,255],[-10,255,0]]],np.int16)
        self.assert_masks(rgb,CUSTOM_COLOURS,40)
        self.assert_masks(rgb.astype(float),DEFAULT_COLOURS,40)
        self.assert_masks(rgb.astype(np.uint8),CUSTOM_COLOURS,300)
        self.assert_masks(rgb.astype(np.uint8),CUSTOM_COLOURS,-1)
