"""Selected vital miss replay: quantify profile agreement without live promotion."""
import unittest
import numpy as np
from bundle_06347_1328_vitals import cases
from vital_digits import exact_native_pair,recognise_vital_gray
from vitals import _fill_from_mask,compatible_pair

class Bundle1328VitalsTests(unittest.TestCase):
    def test_recorded_fill_geometry_and_native_guard(self):
        counts=[0,0,0]
        expected=[(260,387),(260,387),(259,387)]+[(255,380)]*2+[(195,380)]*6+[(57,380)]*4
        for i,kind,gray,masks in cases():
            pair=exact_native_pair(gray)
            self.assertEqual(pair,expected[i])
            fractions=[_fill_from_mask(mask) for mask in masks]
            self.assertEqual(fractions[0],96/153 if i<5 else 72/153 if i<11 else None)
            self.assertIsNone(recognise_vital_gray(gray,fractions[0]))
            for j,f in enumerate(fractions):
                counts[j]+=int(compatible_pair(pair,f))
            if i>=11:self.assertEqual(fractions,[None,None,None])
        self.assertEqual(counts[:2],[0,9])
        self.assertEqual(counts[2],9)
        print('1328 VITAL PROFILE AGREEMENT:',counts,'of 15 selected misses; no live promotion')

    def test_blank_and_disconnected_fill_controls(self):
        for _,_,gray,masks in cases():
            for mask in masks:
                blank=np.zeros_like(mask)
                self.assertIsNone(recognise_vital_gray(gray,_fill_from_mask(blank)))
                detached=blank.copy();detached[:,90:100]=True
                self.assertIsNone(recognise_vital_gray(gray,_fill_from_mask(detached)))
