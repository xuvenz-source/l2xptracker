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

    def test_diagnostic_mask_reuse_preserves_exact_reports_and_neutral_policy(self):
        from vitals import _fill_from_mask
        count=0
        for cohort,kind,pair,ends,gray,masks in cases():
            fraction=_fill_from_mask(masks[0])
            rgb=np.repeat(gray[:,:,None],3,axis=2)
            # Change colour independently of the native luminance input.
            rgb[0,0]=(255,0,0)
            reader=digits.luminance_mask_reader(gray)
            expected_native=digits.native_miss_evidence(gray,fraction)
            expected_neutral=digits.neutral_vital_evidence(rgb,gray,fraction)
            with patch('vital_digits.luminance_mask_reader',side_effect=AssertionError('duplicate reader')):
                self.assertEqual(digits.native_miss_evidence(gray,fraction,_mask_for=reader),expected_native)
                self.assertEqual(digits.neutral_vital_evidence(rgb,gray,fraction,_mask_for=reader),expected_neutral)
            for t in (140,175):
                np.testing.assert_array_equal(reader(t),gray>=t)
            count+=1
        self.assertEqual(count,19)

    def test_native_miss_diagnostics_share_current_reader_after_decode(self):
        from vital_monitor import VitalMonitor
        from vitals import _fill_from_mask
        m=VitalMonitor()
        for cohort,kind,pair,ends,gray,masks in cases():
            if cohort=='success':continue
            fraction=_fill_from_mask(masks[0])
            if fraction is None:continue
            rgb=np.repeat(gray[:,:,None],3,axis=2)
            current,reader,exact=m.native_geometry_for(kind,gray.shape,gray.tobytes())
            exact()
            with patch('vital_digits.luminance_mask_reader',side_effect=AssertionError('duplicate reader')),patch(
                    'vital_monitor.luminance_mask_reader',side_effect=AssertionError('duplicate geometry')):
                self.assertTrue(m.record_native_miss(kind,rgb,current,fraction,_mask_for=reader))
                self.assertIs(m.native_geometry_for(kind,gray.shape,gray.tobytes())[1],reader)
            self.assertEqual(m.native_misses[kind]['thresholds'],digits.native_miss_evidence(gray,fraction)['thresholds'])
