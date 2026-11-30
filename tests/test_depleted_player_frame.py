import unittest
from decimal import Decimal
from unittest.mock import Mock

import numpy as np
from PIL import Image
from player_frame import fit_player_geometry, verified_player_frame
from vitals import bar_fraction


def sample(width=153, hp=0.55, mp=0.32, spacing=13, height=10):
    # Approximate the native dark red/blue empty tracks, independent of fill.
    # This is a synthetic regression, not a captured client screenshot.
    x,t=18,41
    rgb=np.full((87,width+30,3),(40,48,30),dtype=np.uint8)
    for y,f,bright,dim in (
        (t,hp,(180,35,35),(63,44,39)),
        (t+spacing,mp,(20,60,180),(24,42,60)),
    ):
        rgb[y:y+height,x:x+width]=dim
        rgb[y:y+height,x:x+round(width*f)]=bright
    return rgb


class DepletedPlayerFrameTests(unittest.TestCase):
    def test_full_width_and_xp_center_independent_of_fill(self):
        for width in (80,110,153,246,475):
            expected=fit_player_geometry(sample(width,1,1))
            self.assertIsNotNone(expected)
            for hp,mp in ((.55,.32),(.1,.08),(0,0),(0,.8),(.9,0)):
                with self.subTest(width=width,hp=hp,mp=mp):
                    rgb=sample(width,hp,mp)
                    self.assertEqual(fit_player_geometry(rgb),expected)
                    for kind,f in (('hp',hp),('mp',mp)):
                        r=expected[1][kind]
                        x,y,w,h=(r[k] for k in ('left','top','width','height'))
                        bar=rgb[y:y+h,x:x+w]
                        actual=bar_fraction(bar,kind)
                        if f==0:self.assertIsNone(actual)
                        else:self.assertAlmostEqual(actual,round(width*f)/width)

    def test_compact_spacing_text_gaps_and_padding(self):
        rgb=sample(110,.55,.32,spacing=9,height=7)
        rgb[41:48,50:58]=(255,255,255)
        rgb[50:57,72:80]=(255,255,255)
        geometry=fit_player_geometry(rgb)
        self.assertIsNotNone(geometry)
        self.assertEqual(geometry[1]['hp']['width'],110)
        self.assertEqual(geometry[0]['percent']['left']+geometry[0]['percent']['width']//2,73)
        padded=fit_player_geometry(np.pad(rgb,((5,6),(7,8),(0,0))))
        for original,shifted in zip(geometry,padded):
            for key,r in original.items():
                self.assertEqual(shifted[key],dict(r,left=r['left']+7,top=r['top']+5))

    def test_reject_clipped_tracks_and_ambiguous_frames(self):
        rgb=sample(153,.55,.5)
        for bad in (rgb[:,:120],rgb[:,20:],rgb[20:],np.concatenate((rgb,rgb),axis=0)):
            self.assertIsNone(fit_player_geometry(bad))

    def test_reports_failure_stage_without_accepting_partial_read(self):
        image=Image.fromarray(sample())
        for reads,reason in (([None],'level'),([20,None],'percent')):
            failure=Mock()
            self.assertIsNone(verified_player_frame(image,Mock(side_effect=reads),on_failure=failure))
            failure.assert_called_once_with(reason)
        failure=Mock()
        reader=Mock()
        self.assertIsNone(verified_player_frame(Image.new('RGB',(183,87)),reader,on_failure=failure))
        reader.assert_not_called()
        failure.assert_called_once_with('geometry')
        failure=Mock()
        result=verified_player_frame(image,Mock(side_effect=[20,Decimal('54.40')]),include_bars=True,on_failure=failure)
        self.assertEqual(result[1],dict(level=20,percent=Decimal('54.40')))
        self.assertEqual(result[2]['mp']['width'],153)
        failure.assert_not_called()
