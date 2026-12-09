import unittest
from unittest.mock import patch
import numpy as np
from vital_monitor import VitalMonitor
from vitals import FillTrackReader,endpoint_fraction_for_bar,bar_fraction

class VitalFillIdentityTests(unittest.TestCase):
    def bar(self,end):
        bar=np.zeros((10,155,3),np.uint8)
        bar[:,:end]=(180,20,20)
        return bar

    def test_changed_endpoint_crop_cannot_reuse_previous_production_identity(self):
        m=VitalMonitor();a=self.bar(30);b=self.bar(90)
        self.assertEqual(m.fraction_for('hp',a),30/155)
        self.assertEqual(m.endpoint_fraction_for('hp',a),30/155)
        self.assertEqual(m.endpoint_fraction_for('hp',b),90/155)
        self.assertEqual(m.endpoint_fraction_for('hp',a),30/155)
        self.assertEqual(m.endpoint_fraction_for('hp',self.bar(0)),None)
        self.assertEqual(m.endpoint_fraction_for('hp',a),30/155)
        self.assertEqual(m.fill_attempts['hp'][1],30/155)

    def test_one_current_frame_key_serves_both_estimators(self):
        m=VitalMonitor();bar=self.bar(60);reader=FillTrackReader(bar,'hp')
        key=reader.identity()
        self.assertIs(key,reader.identity())
        self.assertEqual(m.fraction_for('hp',bar,_reader=reader),60/155)
        self.assertEqual(m.endpoint_fraction_for('hp',bar,_reader=reader),60/155)
        self.assertIs(m.fill_attempts['hp'][0],key)
        self.assertIs(m.endpoint_attempts['hp'][0],key)
        copy=bar.copy();new_reader=FillTrackReader(copy,'hp')
        with patch('vital_monitor.bar_fraction',side_effect=AssertionError('identical cached fill')),patch(
                'vital_monitor.endpoint_fraction_for_bar',side_effect=AssertionError('identical cached endpoint')):
            self.assertEqual(m.fraction_for('hp',copy,_reader=new_reader),60/155)
            self.assertEqual(m.endpoint_fraction_for('hp',copy,_reader=new_reader),60/155)

    def test_no_production_entry_still_allows_bounded_exact_endpoint_cache(self):
        m=VitalMonitor();bar=self.bar(30)
        with patch('vital_monitor.endpoint_fraction_for_bar',wraps=endpoint_fraction_for_bar) as read:
            self.assertEqual(m.endpoint_fraction_for('hp',bar),30/155)
            self.assertEqual(m.endpoint_fraction_for('hp',bar.copy()),30/155)
            read.assert_called_once()
        self.assertNotIn('hp',m.fill_attempts)
        m.clear_evidence()
        self.assertNotIn('hp',m.endpoint_attempts)

    def test_oversized_crop_retires_both_cache_entries(self):
        m=VitalMonitor();bar=self.bar(40)
        m.fraction_for('hp',bar);m.endpoint_fraction_for('hp',bar)
        with patch('vital_monitor.FILL_CACHE_MAX_BYTES',1):
            self.assertEqual(m.fraction_for('hp',bar),bar_fraction(bar,'hp'))
            self.assertEqual(m.endpoint_fraction_for('hp',bar),endpoint_fraction_for_bar(bar,'hp'))
            self.assertNotIn('hp',m.fill_attempts)
            self.assertNotIn('hp',m.endpoint_attempts)

    def test_profile_mask_buffers_are_owned_and_do_not_mutate_shared_channels(self):
        from vitals import FILL_PROFILES,DARK_DIAGNOSTIC_PROFILES,_fill_colour_channels,_fill_profile_mask
        rng=np.random.default_rng(6355)
        raw=rng.integers(0,256,(12,310,3),dtype=np.uint8)
        for crop in (raw[:,::2],raw[:,::-2],raw[:,::2].astype(np.int16)):
            original=crop.copy()
            for kind in ('hp','mp'):
                channels=_fill_colour_channels(crop,kind)
                saved=tuple(a.copy() for a in channels)
                masks=[]
                for profile in (*FILL_PROFILES[kind],*DARK_DIAGNOSTIC_PROFILES[kind]):
                    c,a,b=channels;minimum,x,y=profile
                    expected=(c>minimum)&(a>x)&(b>y)
                    mask=_fill_profile_mask(channels,profile)
                    np.testing.assert_array_equal(mask,expected)
                    self.assertFalse(any(np.shares_memory(mask,v) for v in channels))
                    self.assertFalse(any(np.shares_memory(mask,v) for v in masks))
                    masks.append(mask)
                masks[0].fill(False)
                for a,b in zip(channels,saved):np.testing.assert_array_equal(a,b)
                np.testing.assert_array_equal(crop,original)
