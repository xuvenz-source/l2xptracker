"""Exact two-icon witness remains a conservative offline presence candidate."""
import unittest
import numpy as np
from target_icon_witness import RECORDS,inspect,TargetIconWitness,training_envelopes
from target_bar_audit import REGION
from target_recognition import TargetRecognition
from glyph_core import unpack_mask


def fixture():
    frame=np.zeros((45,160,3),np.uint8)
    for x,y,w,h,t,required,_ in RECORDS:
        mask=unpack_mask(bytes.fromhex(required),h,w)
        frame[y:y+h,x:x+w][mask]=(t,t-25,t-70)
    return frame


class IconWitnessTests(unittest.TestCase):
    def test_both_icons_without_name_or_red_bar(self):
        frame=fixture();result=inspect(frame,REGION)
        self.assertEqual(result['state'],'target')
        self.assertTrue(all(r['missing']==r['extra']==0 for r in result['anchors']))
        frame[22:44]=255;frame[4:22,19:144]=255
        self.assertEqual(inspect(frame,REGION)['state'],'target')

    def test_missing_or_extra_ink_at_either_anchor_abstains(self):
        for x,y,w,h,t,req,allow in RECORDS:
            frame=fixture();mask=unpack_mask(bytes.fromhex(req),h,w)
            a,b=np.argwhere(mask)[0];frame[y+a,x+b]=0
            self.assertEqual(inspect(frame,REGION)['state'],'unknown')
            frame=fixture();mask=unpack_mask(bytes.fromhex(allow),h,w)
            a,b=np.argwhere(~mask)[0];frame[y+a,x+b]=255
            self.assertEqual(inspect(frame,REGION)['state'],'unknown')

    def test_one_icon_blank_bright_and_wrong_geometry(self):
        for start,stop in ((2,17),(144,155)):
            frame=fixture();frame[:,start:stop]=0
            self.assertEqual(inspect(frame,REGION)['state'],'unknown')
        for frame in (np.zeros((45,160,3),np.uint8),np.full((45,160,3),255,np.uint8),fixture()[:44],fixture().astype(float)):
            self.assertEqual(inspect(frame,REGION)['state'],'unknown')
        self.assertEqual(inspect(fixture(),dict(REGION,left=20))['reason'],'unsupported_geometry')

    def test_presence_composition_never_names_without_witness(self):
        from unittest.mock import Mock
        glyphs=Mock();glyphs.read_details.return_value=('Bee','verified')
        p=TargetRecognition(TargetIconWitness(REGION),glyphs,REGION)
        self.assertIsNone(p.recognize(np.zeros((45,160,3),np.uint8))['name'])
        glyphs.read_details.assert_not_called()
        self.assertEqual(p.recognize(fixture())['name'],'Bee')
        glyphs.read_details.return_value=('Bee','ambiguous')
        self.assertIsNone(p.recognize(fixture())['name'])

    def test_envelope_derivation_is_explicit_and_detached(self):
        frame=fixture();before=frame.copy()
        expected=tuple((r[-2],r[-2]) for r in RECORDS)
        self.assertEqual(training_envelopes([frame,frame]),expected)
        self.assertTrue(np.array_equal(frame,before))
        with self.assertRaises(ValueError):training_envelopes([])
        with self.assertRaises(ValueError):training_envelopes([frame[:44]])

if __name__=='__main__':unittest.main()
