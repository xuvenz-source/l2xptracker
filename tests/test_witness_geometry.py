"""Exact foreground geometry must remain identical to the original coordinate scan."""
import unittest
import numpy as np
from verified_rewards_06330 import ink_bounds

class WitnessGeometryTests(unittest.TestCase):
    def test_axis_bounds_match_original_coordinate_extrema(self):
        rng=np.random.default_rng(6340)
        for h,w in ((14,30),(19,345),(40,2048),(1,1),(0,0)):
            for density in (0.,.001,.08,.5,1.):
                mask=rng.random((h,w))<density
                for view in (mask,mask[::-1,::-1],mask[:,::2],mask.T):
                    ys,xs=np.where(view)
                    expected=(int(ys.min()),int(ys.max())+1,int(xs.min()),int(xs.max())+1) if len(ys) else None
                    self.assertEqual(ink_bounds(view),expected)

    def test_single_pixel_and_disconnected_extents(self):
        mask=np.zeros((19,345),bool)
        self.assertIsNone(ink_bounds(mask))
        mask[5,23]=True
        self.assertEqual(ink_bounds(mask),(5,6,23,24))
        mask[14,223]=True
        self.assertEqual(ink_bounds(mask),(5,15,23,224))
