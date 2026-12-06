"""Preserve fill authority and compare final 0.63.47 selected miss evidence."""
import unittest
from collections import Counter
import numpy as np
from bundle_06347_1441_vitals import cases
from vital_digits import exact_native_pair,recognise_vital_gray
from vitals import _fill_geometry,compatible_pair


class Final06347VitalTests(unittest.TestCase):
    def test_exact_native_pairs_and_profile_agreement(self):
        count=[0,0,0];observed=Counter()
        for kind,pair,production,gray,masks in cases():
            self.assertEqual(exact_native_pair(gray),pair)
            profiles=[_fill_geometry(mask.sum(0),mask.shape[0]) for mask in masks]
            self.assertEqual(profiles[0][0],production)
            self.assertIsNone(recognise_vital_gray(gray,production))
            self.assertEqual(recognise_vital_gray(gray,pair[0]/pair[1]),pair)
            for i,(fraction,_) in enumerate(profiles):
                count[i]+=int(compatible_pair(pair,fraction))
            if pair in ((36,380),(59,380)):
                self.assertFalse(any(compatible_pair(pair,f) for f,_ in profiles))
            if pair==(280,380):
                self.assertEqual(profiles[0],(None,'sparse_coverage'))
                self.assertTrue(compatible_pair(pair,profiles[1][0]))
            observed[kind,pair]+=1
        self.assertEqual(sum(observed.values()),17)
        self.assertEqual(observed['mp',(36,380)],7)
        self.assertEqual(observed['mp',(59,380)],3)
        self.assertEqual(count,[0,6,7])
        print('1441 VITAL PROFILE AGREEMENT:',count,'of 17 selected observations; overlap possible')

    def test_missing_fill_and_detached_colour_never_verify_native_digits(self):
        for _,_,_,gray,masks in cases():
            for mask in masks:
                empty=np.zeros_like(mask)
                detached=empty.copy();detached[:,90:100]=True
                for control in (empty,detached):
                    fraction,_=_fill_geometry(control.sum(0),control.shape[0])
                    self.assertIsNone(recognise_vital_gray(gray,fraction))
