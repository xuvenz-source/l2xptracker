"""Opt-in fill diagnostics preserve geometry without changing fill authority."""
import unittest
import numpy as np
from vitals import fill_colour_evidence,bar_fraction
from vital_monitor import VitalMonitor,MISSING_FILL_HISTORY_LIMIT


class FillSpatialEvidenceTests(unittest.TestCase):
    def test_packed_profiles_reconstruct_original_masks_and_marginals(self):
        rng=np.random.default_rng(6347)
        for kind in ('hp','mp'):
            for h,w in ((5,65),(10,153),(26,512)):
                bar=rng.integers(0,256,(h,w,3),dtype=np.uint8)
                r,g,b=bar.astype(np.int16).transpose(2,0,1)
                report=fill_colour_evidence(bar,kind)
                self.assertEqual(report['profiles'][0]['candidate_fraction'],bar_fraction(bar,kind))
                for p in report['profiles']:
                    a,c=p['contrast_min_exclusive']
                    expected=(r>p['channel_min_exclusive'])&(r-g>a)&(r-b>c) if kind=='hp' else (b>p['channel_min_exclusive'])&(b-r>a)&(b-g>c)
                    packed=bytes.fromhex(p['packed_hex'])
                    self.assertEqual(len(packed),(h*w+7)//8)
                    restored=np.unpackbits(np.frombuffer(packed,np.uint8),count=h*w).reshape(h,w)
                    np.testing.assert_array_equal(restored,expected)
                    self.assertEqual(p['column_counts'],expected.sum(0).tolist())
                    self.assertEqual(p['row_counts'],expected.sum(1).tolist())

    def test_different_spatial_masks_with_equal_marginals_remain_distinct(self):
        m=VitalMonitor()
        for swapped in (False,True,False):
            bar=np.zeros((10,153,3),np.uint8)
            for y,x in ((0,22),(1,21)) if swapped else ((0,21),(1,22)):
                bar[y,x]=(0,0,255)
            self.assertIsNone(m.fraction_for('mp',bar))
            m.record_missing_fill('mp',bar)
        history=m.native_miss_report()['missing_fill_history']['mp']
        self.assertEqual(len(history),2)
        for a,b in zip(history[0]['profiles'],history[1]['profiles']):
            self.assertEqual(a['column_counts'],b['column_counts'])
            self.assertEqual(a['row_counts'],b['row_counts'])
            self.assertNotEqual(a['packed_hex'],b['packed_hex'])
        for i in range(10):
            bar=np.zeros((10,153,3),np.uint8);bar[0,40+i]=(0,0,255)
            self.assertIsNone(m.fraction_for('mp',bar))
            m.record_missing_fill('mp',bar)
        self.assertEqual(len(m.native_miss_report()['missing_fill_history']['mp']),MISSING_FILL_HISTORY_LIMIT)
        report=m.native_miss_report()
        report['missing_fill']['mp']['profiles'][0]['packed_hex']='bad'
        self.assertNotEqual(m.native_miss_report()['missing_fill']['mp']['profiles'][0]['packed_hex'],'bad')

    def test_out_of_bounds_crops_never_export_masks(self):
        for h,w in ((4,153),(27,153),(10,64),(10,513)):
            self.assertIsNone(fill_colour_evidence(np.zeros((h,w,3),np.uint8),'mp'))


    def test_success_controls_are_stratified_rate_limited_and_detached(self):
        from test_vital_digits import sample
        from unittest.mock import patch
        m=VitalMonitor()
        pair,_,rgb=sample(2);gray=rgb[:,:,0].copy()
        partial=np.zeros((10,153,3),np.uint8);partial[:,:136]=(180,20,20)
        full=np.zeros_like(partial);full[:]=(180,20,20)
        full_pair,_,full_rgb=sample(0);full_gray=full_rgb[:,:,0].copy()
        with patch('vital_monitor.fill_colour_evidence',wraps=fill_colour_evidence) as build:
            m.record_fill_control('hp',partial,pair,136/153,gray.shape,gray.tobytes(),10)
            for now in range(11,100):
                m.record_fill_control('hp',partial,pair,136/153,gray.shape,gray.tobytes(),now)
            m.record_fill_control('hp',full,full_pair,1.,full_gray.shape,full_gray.tobytes(),12)
            build.assert_called_once()
            m.record_fill_control('hp',full,full_pair,1.,full_gray.shape,full_gray.tobytes(),15)
            self.assertEqual(build.call_count,2)
            m.record_fill_control('hp',partial,pair,.2,gray.shape,gray.tobytes(),30)
            self.assertEqual(build.call_count,2)
        report=m.native_miss_report()
        controls=report['success_controls']['hp']
        self.assertEqual([r['band'] for r in controls],[4,5])
        self.assertEqual(controls[0]['pair'],list(pair))
        self.assertEqual(controls[0]['numeric_comparison']['pair_outcome'],'verified')
        self.assertEqual(controls[0]['fill_colour_comparison']['profiles'][0]['candidate_fraction'],136/153)
        controls[0]['pair'][0]=0
        self.assertEqual(m.native_miss_report()['success_controls']['hp'][0]['pair'],list(pair))
        m.clear_native_misses()
        self.assertEqual(m.native_miss_report()['success_controls'],{})

    def test_success_controls_require_actual_native_and_fill_compatibility(self):
        from test_vital_digits import sample
        m=VitalMonitor();pair,_,rgb=sample(2);gray=rgb[:,:,0].copy()
        bar=np.zeros((10,153,3),np.uint8);bar[:,:136]=(180,20,20)
        # Claimed fill is compatible, but does not match actual production mask.
        m.record_fill_control('hp',bar,pair,.87,gray.shape,gray.tobytes(),10)
        self.assertFalse(m.fill_controls['hp'])
        # Actual fill matches, but exact digit masks are absent.
        blank=np.zeros_like(gray)
        m.record_fill_control('hp',bar,pair,136/153,blank.shape,blank.tobytes(),20)
        self.assertFalse(m.fill_controls['hp'])


    def test_success_controls_refresh_only_after_interval_and_valid_replacement(self):
        from test_vital_digits import sample
        from unittest.mock import patch
        from datetime import datetime,timezone,timedelta
        from vital_monitor import FILL_CONTROL_REFRESH
        m=VitalMonitor();pair,_,rgb=sample(0);gray=rgb[:,:,0].copy()
        bar=np.zeros((10,153,3),np.uint8);bar[:]=(180,20,20)
        start=datetime(2026,12,6,14,0,tzinfo=timezone.utc)
        with patch('vital_monitor.datetime') as clock,patch('vital_monitor.fill_colour_evidence',wraps=fill_colour_evidence) as build:
            clock.now.return_value=start
            m.record_fill_control('hp',bar,pair,1.,gray.shape,gray.tobytes(),10.)
            original=m.native_miss_report()['success_controls']['hp'][0]
            clock.now.return_value=start+timedelta(seconds=FILL_CONTROL_REFRESH)
            m.record_fill_control('hp',bar,pair,1.,gray.shape,gray.tobytes(),9.+FILL_CONTROL_REFRESH)
            build.assert_called_once()
            # An expired control is not discarded for a failed refresh.
            blank=np.zeros_like(gray)
            m.record_fill_control('hp',bar,pair,1.,blank.shape,blank.tobytes(),10.+FILL_CONTROL_REFRESH)
            self.assertEqual(m.native_miss_report()['success_controls']['hp'][0],original)
            m.record_fill_control('hp',bar,pair,1.,gray.shape,gray.tobytes(),11.+FILL_CONTROL_REFRESH)
            self.assertEqual(build.call_count,2)
            clock.now.return_value=start+timedelta(seconds=FILL_CONTROL_REFRESH+5)
            m.record_fill_control('hp',bar,pair,1.,gray.shape,gray.tobytes(),15.+FILL_CONTROL_REFRESH)
            self.assertEqual(build.call_count,3)
        refreshed=m.native_miss_report()['success_controls']['hp']
        self.assertEqual(len(refreshed),1)
        self.assertEqual(refreshed[0]['recorded_at'],(start+timedelta(seconds=FILL_CONTROL_REFRESH+5)).isoformat())
        self.assertEqual(refreshed[0]['numeric_comparison'],original['numeric_comparison'])
        self.assertEqual(refreshed[0]['fill_colour_comparison'],original['fill_colour_comparison'])
        m.clear_native_misses()
        self.assertEqual(m.fill_control_recorded,{'hp':{},'mp':{}})


    def test_active_band_comparison_is_exported_without_changing_production_fraction(self):
        from vitals import anchored_band_fraction
        from unittest.mock import patch
        for kind,rgb in (('hp',(180,20,20)),('mp',(20,20,180))):
            bar=np.zeros((12,155,3),np.uint8)
            bar[2:10,:30]=rgb
            bar[2:5,30:37]=rgb
            original=bar_fraction(bar,kind)
            self.assertEqual(original,30/155)
            with patch('vitals.anchored_band_fraction',wraps=anchored_band_fraction) as compare:
                self.assertEqual(bar_fraction(bar,kind),original)
                compare.assert_not_called()
                report=fill_colour_evidence(bar,kind)
                compare.assert_called_once()
            expected=(bar[:,:,0]>95) if kind=='hp' else (bar[:,:,2]>100)
            fraction,reason=anchored_band_fraction(expected)
            self.assertEqual(fraction,37/155)
            self.assertEqual(report['anchored_band_comparison'],dict(
                candidate_fraction=fraction,geometry_reason=reason,profile='production'))
            self.assertEqual(report['profiles'][0]['candidate_fraction'],original)

    def test_shared_fill_profiles_match_original_signed_masks_at_byte_boundaries(self):
        from vitals import _fill_colour_channels,_fill_profile_mask,FILL_PROFILES
        # Exhaustively vary the two contrast channels at each important
        # foreground boundary, including values that would wrap in uint8.
        values=np.arange(256,dtype=np.uint8)
        a,b=np.meshgrid(values,values,indexing='ij')
        for kind,profiles in (('hp',((95,45,50),(75,35,40),(55,25,30))),
                              ('mp',((100,85,45),(80,65,35),(60,45,25)))):
            self.assertEqual(FILL_PROFILES[kind],profiles)
            for value in sorted({0,255,*[t+d for t,_,_ in profiles for d in (-1,0,1)]}):
                channel=np.full_like(a,value)
                rgb=np.stack((channel,a,b) if kind=='hp' else (a,b,channel),axis=-1)
                r,g,blue=rgb.astype(np.int16).transpose(2,0,1)
                original=(r,r-g,r-blue) if kind=='hp' else (blue,blue-r,blue-g)
                actual=_fill_colour_channels(rgb,kind)
                self.assertTrue(np.shares_memory(actual[0],rgb))
                for minimum,x,y in profiles:
                    expected=(original[0]>minimum)&(original[1]>x)&(original[2]>y)
                    np.testing.assert_array_equal(_fill_profile_mask(actual,(minimum,x,y)),expected)

    def test_fill_profiles_preserve_strided_capture_and_unusual_dtype_policy(self):
        from vitals import _fill_colour_channels,_fill_profile_mask,FILL_PROFILES,_fill_from_mask
        rng=np.random.default_rng(6350)
        raw=rng.integers(0,256,size=(12,310,3),dtype=np.uint8)
        for bar in (raw[:,::2],raw[:,::-2],raw[:,::2].astype(np.int32)-100,
                    raw[:,::2].astype(np.float32)+.75):
            for kind in ('hp','mp'):
                r,g,b=bar.astype(np.int16).transpose(2,0,1)
                expected=(r>95)&(r-g>45)&(r-b>50) if kind=='hp' else (b>100)&(b-r>85)&(b-g>45)
                actual=_fill_profile_mask(_fill_colour_channels(bar,kind),FILL_PROFILES[kind][0])
                np.testing.assert_array_equal(actual,expected)
                self.assertEqual(bar_fraction(bar,kind),_fill_from_mask(expected))

    def test_paired_endpoint_rejects_unreliable_geometry(self):
        from vitals import paired_endpoint_fraction,_fixed_endpoint_fraction
        p=np.zeros((12,155),bool);p[3:11,1:9]=True
        m=p.copy();m[1:3,1:9]=True
        for mask in (p,m):
            mask[8:11,17:25]=True
        self.assertEqual(paired_endpoint_fraction(p,m),(25/155,'candidate'))
        cases=[]
        wrong=m.copy();wrong[8,24]=False
        # Explicit violation of nestedness.
        cases.append((p,wrong,'non_nested'))
        split=p.copy();split[6]=False
        cases.append((split,m,'weak_anchor'))
        empty=np.zeros_like(p)
        cases.append((empty,m,'weak_anchor'))
        tail=p.copy();tail[9:11,100:102]=True
        weak=m.copy();weak[9:11,100:102]=True
        cases.append((tail,weak,'sparse_endpoint'))
        distant=p.copy();distant[9:11,40:44]=True
        moderate=m.copy();moderate[9:11,40:44]=True
        cases.append((distant,moderate,'detached_tail'))
        disagreement=m.copy();disagreement[8:11,25:30]=True
        cases.append((p,disagreement,'endpoint_disagreement'))
        for low,high,reason in cases:
            with self.subTest(reason=reason):
                self.assertEqual(paired_endpoint_fraction(low,high),(None,reason))
        self.assertEqual(paired_endpoint_fraction(p,p[:,:154]),(None,'geometry'))

    def test_paired_endpoint_is_opt_in_diagnostic_only(self):
        from vitals import paired_endpoint_fraction,_fixed_endpoint_fraction
        from unittest.mock import patch
        bar=np.zeros((12,155,3),np.uint8)
        bar[3:11,1:9]=(0,20,180)
        bar[1:3,1:9]=(0,20,95)
        bar[8:11,17:25]=(0,20,180)
        original=bar_fraction(bar,'mp')
        with patch('vitals._fixed_endpoint_fraction',wraps=_fixed_endpoint_fraction) as compare:
            self.assertEqual(bar_fraction(bar,'mp'),original)
            compare.assert_not_called()
            report=fill_colour_evidence(bar,'mp')
            compare.assert_called_once()
        self.assertEqual(report['profiles'][0]['candidate_fraction'],original)
        self.assertEqual(report['paired_endpoint_comparison'],
                         dict(candidate_fraction=25/155,geometry_reason='candidate',
                              profiles=['production','moderate']))

    def test_dark_colour_profiles_are_diagnostic_only_and_exact(self):
        from vitals import DARK_DIAGNOSTIC_PROFILES,endpoint_fraction_for_bar,_dark_colour_evidence
        from unittest.mock import patch
        for kind,rgb in (('hp',(42,0,0)),('mp',(0,0,42))):
            bar=np.zeros((12,155,3),np.uint8)
            bar[2:10,:20]=rgb
            with patch('vitals._dark_colour_evidence',wraps=_dark_colour_evidence) as compare:
                self.assertIsNone(bar_fraction(bar,kind))
                self.assertIsNone(endpoint_fraction_for_bar(bar,kind))
                compare.assert_not_called()
                report=fill_colour_evidence(bar,kind)
                compare.assert_called_once()
                dark=report['dark_colour_comparison']
                self.assertEqual(len(dark['profiles']),2)
                for profile,thresholds in zip(dark['profiles'],DARK_DIAGNOSTIC_PROFILES[kind]):
                    minimum,a,b=thresholds
                    r,g,blue=bar.astype(np.int16).transpose(2,0,1)
                    expected=(r>minimum)&(r-g>a)&(r-blue>b) if kind=='hp' else (blue>minimum)&(blue-r>a)&(blue-g>b)
                    decoded=np.unpackbits(np.frombuffer(bytes.fromhex(profile['packed_hex']),np.uint8),count=12*155).reshape(12,155)
                    np.testing.assert_array_equal(decoded,expected)
                    self.assertEqual(profile['row_counts'],expected.sum(1).tolist())
                    self.assertEqual(profile['column_counts'],expected.sum(0).tolist())
                    self.assertNotIn('candidate_fraction',profile)
                self.assertIsNone(report['profiles'][0]['candidate_fraction'])
                self.assertIsNone(report['paired_endpoint_comparison']['candidate_fraction'])
                # Successful controls do not pay for extra dark evidence.
                bright=bar.copy();bright[2:10,:20]=(180,0,0) if kind=='hp' else (0,0,180)
                self.assertNotIn('dark_colour_comparison',fill_colour_evidence(bright,kind))
                compare.assert_called_once()

    def test_dark_mask_identity_preserves_distinct_missing_fill_samples(self):
        m=VitalMonitor()
        for end in (10,15,10):
            bar=np.zeros((12,155,3),np.uint8);bar[2:10,:end]=(42,0,0)
            self.assertIsNone(m.fraction_for('hp',bar))
            m.record_missing_fill('hp',bar)
        history=m.native_miss_report()['missing_fill_history']['hp']
        self.assertEqual(len(history),2)
        self.assertEqual(history[0]['profiles'],history[1]['profiles'])
        self.assertNotEqual(history[0]['dark_colour_comparison'],history[1]['dark_colour_comparison'])
        self.assertEqual(history[-1]['dark_colour_comparison']['profiles'][0]['column_counts'][:10],[8]*10)
        for end in range(20,20+MISSING_FILL_HISTORY_LIMIT+1):
            bar=np.zeros((12,155,3),np.uint8);bar[2:10,:end]=(42,0,0)
            m.fraction_for('hp',bar);m.record_missing_fill('hp',bar)
        self.assertEqual(len(m.native_miss_report()['missing_fill_history']['hp']),MISSING_FILL_HISTORY_LIMIT)

    def test_sampled_success_includes_dark_background_control_without_live_authority(self):
        from test_vital_digits import sample
        from vitals import _dark_colour_evidence
        from unittest.mock import patch
        m=VitalMonitor()
        pair,_,rgb=sample(2);gray=rgb[:,:,0].copy()
        # Verified 449/505 fill, followed by dark red background outside
        # the production endpoint. The weak mask deliberately sees both.
        bar=np.zeros((10,153,3),np.uint8)
        bar[:,:136]=(180,20,20);bar[:,136:]=(42,0,0)
        fraction=bar_fraction(bar,'hp')
        self.assertEqual(fraction,136/153)
        with patch('vitals._dark_colour_evidence',wraps=_dark_colour_evidence) as dark:
            m.record_fill_control('hp',bar,pair,fraction,gray.shape,gray.tobytes(),10)
            dark.assert_called_once()
            for now in range(11,100):
                m.record_fill_control('hp',bar,pair,fraction,gray.shape,gray.tobytes(),now)
            dark.assert_called_once()
            self.assertEqual(bar_fraction(bar,'hp'),fraction)
            self.assertNotIn('dark_colour_comparison',fill_colour_evidence(bar,'hp'))
            dark.assert_called_once()
        control=m.native_miss_report()['success_controls']['hp'][0]
        fill=control['fill_colour_comparison']
        self.assertEqual(fill['profiles'][0]['candidate_fraction'],fraction)
        self.assertEqual(fill['dark_colour_comparison']['profiles'][0]['column_counts'],[10]*153)
        self.assertEqual(control['pair'],list(pair))
        self.assertNotIn('candidate_fraction',fill['dark_colour_comparison']['profiles'][0])

    def test_fill_reader_is_lazy_and_shared_paths_match_standalone_reports(self):
        from vitals import FillTrackReader,FILL_PROFILES,_fill_colour_channels,_fill_profile_mask,endpoint_fraction_for_bar,paired_endpoint_fraction,_fixed_endpoint_fraction
        from unittest.mock import patch
        rng=np.random.default_rng(6352)
        for kind in ('hp','mp'):
            colour=(180,0,0) if kind=='hp' else (0,0,180)
            bars=[rng.integers(0,256,size=(12,155,3),dtype=np.uint8),
                  np.zeros((12,155,3),np.uint8)]
            track=np.zeros((12,155,3),np.uint8);track[2:10,:60]=colour;track[2:4,60:70]=colour
            bars.append(track)
            for bar in bars:
                expected=(bar_fraction(bar,kind),endpoint_fraction_for_bar(bar,kind),
                          fill_colour_evidence(bar,kind,include_dark_control=True))
                with patch('vitals._fill_colour_channels',wraps=_fill_colour_channels) as channels,patch(
                        'vitals._fill_profile_mask',wraps=_fill_profile_mask) as masks,patch(
                        'vitals._fixed_endpoint_fraction',wraps=_fixed_endpoint_fraction) as endpoint:
                    reader=FillTrackReader(bar,kind)
                    channels.assert_not_called();masks.assert_not_called()
                    actual=(bar_fraction(bar,kind,_reader=reader),
                            endpoint_fraction_for_bar(bar,kind,_reader=reader),
                            fill_colour_evidence(bar,kind,include_dark_control=True,_reader=reader))
                    self.assertEqual(actual,expected)
                    channels.assert_called_once()
                    self.assertEqual(masks.call_count,5)
                    endpoint.assert_called_once()
                    self.assertEqual(endpoint_fraction_for_bar(bar,kind,_reader=reader),expected[1])
                    endpoint.assert_called_once()
                    self.assertEqual(set(reader._masks),set(FILL_PROFILES[kind]))

    def test_current_reader_reuses_production_geometry_and_column_occupancy(self):
        from vitals import FillTrackReader,FILL_PROFILES,_fill_geometry
        from unittest.mock import patch
        for kind in ('hp','mp'):
            bar=np.zeros((12,155,3),np.uint8)
            bar[2:10,:60]=(180,0,0) if kind=='hp' else (0,0,180)
            bar[2:4,60:70]=(180,0,0) if kind=='hp' else (0,0,180)
            expected=fill_colour_evidence(bar,kind,include_dark_control=True)
            reader=FillTrackReader(bar,kind)
            with patch('vitals._fill_geometry',wraps=_fill_geometry) as geometry:
                self.assertEqual(bar_fraction(bar,kind,_reader=reader),60/155)
                geometry.assert_called_once()
                production=reader.geometry(FILL_PROFILES[kind][0])
                report=fill_colour_evidence(bar,kind,include_dark_control=True,_reader=reader)
                self.assertEqual(report,expected)
                # Three full-track profile geometries plus one anchored
                # comparison; production is not evaluated a second time.
                self.assertEqual(geometry.call_count,4)
                self.assertIs(reader.geometry(FILL_PROFILES[kind][0]),production)
                self.assertEqual(bar_fraction(bar,kind,_reader=reader),60/155)
                self.assertEqual(geometry.call_count,4)
                self.assertEqual(production[0].tolist(),report['profiles'][0]['column_counts'])
