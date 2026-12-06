"""Shared native luminance masks retain independent digit tables and fill gates."""
import unittest
from unittest.mock import patch
import numpy as np
import vital_digits as digits
from bundle_06348_1457_vitals import cases


class VitalMaskReuseTests(unittest.TestCase):
    def test_success_and_fill_conflict_parity_on_latest_vital_cohort(self):
        from vitals import _fill_from_mask
        count=0
        for cohort,kind,pair,ends,gray,masks in cases():
            fraction=_fill_from_mask(masks[0])
            reader=digits.luminance_mask_reader(gray)
            exact=digits.exact_pair_reader(gray,_mask_for=reader)
            self.assertEqual(exact(),digits.exact_native_pair(gray))
            self.assertEqual(digits.recognise_vital_gray(gray,fraction,_exact_for=exact),
                             digits.recognise_vital_gray(gray,fraction))
            for tables in (digits.LOOKUP,{140:{},175:{}}):
                self.assertEqual(digits.recognise_vital_gray(gray,fraction,tables,_mask_for=reader),
                                 digits.recognise_vital_gray(gray,fraction,tables))
            for threshold in (140,175):
                np.testing.assert_array_equal(reader(threshold),gray>=threshold)
                self.assertIs(reader(threshold),reader(threshold))
            count+=1
        self.assertEqual(count,19)

    def test_generated_table_path_is_not_allowed_to_reuse_native_decision(self):
        gray=np.zeros((14,100),np.uint8)
        reader=digits.luminance_mask_reader(gray)
        exact=digits.exact_pair_reader(gray,_mask_for=reader)
        with patch('vital_digits.exact_native_pair',return_value=(50,100)) as native:
            self.assertEqual(digits.recognise_vital_gray(gray,.5,_exact_for=exact),(50,100))
            self.assertIsNone(digits.recognise_vital_gray(gray,.5,{140:{},175:{}},_exact_for=exact,_mask_for=reader))
            self.assertEqual(native.call_count,1)
            self.assertIsNone(digits.recognise_vital_gray(gray,.3,_exact_for=exact))
        with self.assertRaises(ValueError):reader(139)

    def test_mask_reader_is_not_shared_between_distinct_crops(self):
        gray=np.array([[139,140,174,175]],np.uint8)
        first=digits.luminance_mask_reader(gray)
        second=digits.luminance_mask_reader(gray+1)
        self.assertEqual(first(140).tolist(),[[False,True,True,True]])
        self.assertEqual(second(140).tolist(),[[True,True,True,True]])
        self.assertEqual(first(175).tolist(),[[False,False,False,True]])
        self.assertEqual(second(175).tolist(),[[False,False,True,True]])
