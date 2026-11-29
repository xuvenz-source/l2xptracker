import unittest
from decimal import Decimal
from unittest.mock import Mock
from PIL import Image
import numpy as np
from player_frame import fit_player_geometry,verified_player_frame
from vitals import clean_vitals,bar_fraction
from leveling import clean_status


def sample(width):
    rgb=np.zeros((87,width+25,3),np.uint8)
    rgb[41:51,18:18+width]=(180,35,35)
    rgb[54:64,18:18+width]=(20,60,180)
    return rgb


class ResizedPlayerFrameTests(unittest.TestCase):
    def test_narrow_frame_and_wide_frame_bind_and_persist(self):
        for width in (80,153,246,475,650):
            with self.subTest(width=width):
                a=sample(width)
                result=verified_player_frame(Image.fromarray(a),Mock(side_effect=[26,Decimal('39.98')]),include_bars=True)
                regions,values,bars=result
                self.assertEqual(values,dict(level=26,percent=Decimal('39.98')))
                self.assertEqual(bars['hp'],dict(left=18,top=41,width=width,height=10))
                self.assertEqual(bars['mp'],dict(left=18,top=54,width=width,height=10))
                frame=dict(left=321,top=185,width=a.shape[1],height=a.shape[0])
                layout=dict(frame=frame,bars=bars)
                self.assertEqual(clean_vitals(layout,1920,1080),layout)
                config=clean_status(dict(binding=['game','class',1920,1080],vitals=layout))
                self.assertEqual(config['vitals'],layout)
                for kind,r in bars.items():
                    bar=a[r['top']:r['top']+r['height'],r['left']:r['left']+r['width']]
                    self.assertEqual(bar_fraction(bar,kind),1)

    def test_position_and_uniform_scale(self):
        a=sample(153)
        original,bars=fit_player_geometry(a)
        shifted,shifted_bars=fit_player_geometry(np.pad(a,((31,17),(44,22),(0,0))))
        for initial,translated in ((original,shifted),(bars,shifted_bars)):
            for key,r in initial.items():
                self.assertEqual(translated[key],dict(r,left=r['left']+44,top=r['top']+31))
        scaled=np.repeat(np.repeat(a,2,axis=0),2,axis=1)
        regions,bars=fit_player_geometry(scaled)
        self.assertEqual(bars['hp']['width'],306)
        self.assertEqual(regions['level']['height'],34)

    def test_missing_clipped_or_ambiguous_rows_still_rejected(self):
        a=sample(153)
        for bad in (a[:,:120],a[12:],a[:65],np.concatenate((a,a),axis=0),np.zeros_like(a)):
            self.assertIsNone(fit_player_geometry(bad))
        self.assertIsNone(verified_player_frame(Image.fromarray(a),Mock(side_effect=[26,None]),include_bars=True))
