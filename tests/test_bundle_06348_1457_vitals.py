"""First 0.63.48 successful controls and selected misses."""
from collections import Counter
import unittest
import numpy as np
from bundle_06348_1457_vitals import cases
from vital_digits import exact_native_pair,recognise_vital_gray
from vitals import _fill_geometry,compatible_pair


class Bundle06348VitalsTests(unittest.TestCase):
    def test_profiles_preserve_successes_and_compare_misses(self):
        counts=Counter()
        totals=Counter()
        for cohort,kind,pair,ends,gray,masks in cases():
            totals[cohort]+=1
            self.assertEqual(exact_native_pair(gray),pair)
            for index,mask in enumerate(masks):
                fraction,reason=_fill_geometry(mask.sum(0),mask.shape[0])
                self.assertEqual(fraction,None if ends[index] is None else ends[index]/155)
                if pair is not None and compatible_pair(pair,fraction):
                    counts[cohort,index]+=1
                if index==0:
                    self.assertEqual(recognise_vital_gray(gray,fraction),pair if cohort=='success' else None)
                if cohort=='missing' and kind=='mp':
                    self.assertEqual(reason,'sparse_coverage')
        self.assertEqual(totals,{'success':8,'conflict':6,'missing':5})
        self.assertEqual([counts['success',i] for i in range(3)],[8,8,8])
        self.assertEqual([counts['conflict',i] for i in range(3)],[0,0,6])
        self.assertEqual([counts['missing',i] for i in range(3)],[0,0,0])
        print('1457 VITAL PROFILE AGREEMENT:',dict(totals),dict(counts))

    def test_numeric_authority_not_supplied_by_alternative_colour(self):
        for cohort,kind,pair,ends,gray,masks in cases():
            for mask in masks:
                for bad in (np.zeros_like(mask),np.pad(np.ones((12,10),bool),((0,0),(90,55)))):
                    fraction,_=_fill_geometry(bad.sum(0),bad.shape[0])
                    self.assertIsNone(recognise_vital_gray(gray,fraction))
            if pair is None:
                for end in ends:
                    self.assertIsNone(recognise_vital_gray(gray,None if end is None else end/155))
