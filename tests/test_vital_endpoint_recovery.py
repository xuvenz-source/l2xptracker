"""Use actual native digit masks with controlled colour-track geometry."""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from vital_monitor import VitalMonitor
from vitals import bar_fraction,endpoint_fraction_for_bar
from leveling import binding_for
from test_v06 import TARGET
from test_vital_digits import sample


class VitalEndpointRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.monitor=VitalMonitor()
        self.app=Mock()
        self.app.target=TARGET;self.app.running=True;self.app.selecting=False
        self.app.run_id=1;self.app.ocr_evidence=None
        self.app.pause_gate.vital_policy.return_value=(0,False)
        self.config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'mp':dict(left=0,top=1,width=246,height=10)}}}
        self.key=(1,0,1,TARGET.hwnd,TARGET.pid)
        self.monitor.key=self.key;self.monitor.next_capture=100
        self.frame=np.zeros((12,246,3),np.uint8)
        self.frame[1:9,:65]=(0,0,180)
        self.frame[1:3,65:76]=(0,0,180)
        _,_,digits=sample(3)
        center=self.frame[:,73:173]
        ink=digits[:,:,0]!=0
        center[ink]=digits[ink]
        self.assertEqual(bar_fraction(self.frame[1:11],'mp'),65/246)
        self.assertEqual(endpoint_fraction_for_bar(self.frame[1:11],'mp'),76/246)

    def tick(self,now,frame=None):
        self.monitor.frames.put((self.key,now,self.frame if frame is None else frame))
        return self.monitor.tick(self.app,self.config,1,now)

    def test_native_recovery_uses_actual_digits_and_keeps_original_diagnostics(self):
        m=self.monitor
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.vital_candidate',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker,patch(
                'vital_monitor.endpoint_fraction_for_bar',wraps=endpoint_fraction_for_bar) as endpoint:
            self.assertEqual(self.tick(10)['mp'],('MP','58/187 - 31%'))
            self.assertEqual(self.tick(10.25)['mp'],('MP','58/187 - 31%'))
            worker.assert_not_called()
            endpoint.assert_called_once()
            self.assertEqual(m.sample[1]['mp'],65/246)
            self.assertEqual(m.latest['mp'][2],65/246)
            self.assertEqual(m.readings['mp'],(76/246,(58,187)))
            self.assertEqual(m.scheduler_gates['mp'],'native_endpoint_verified')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['mp'],'native_endpoint')
            self.assertEqual(m.scheduler_counts['mp']['unresolved_frames'],2)
            self.assertEqual(m.scheduler_counts['mp']['endpoint_recovered_frames'],2)
            self.assertEqual(m.scheduler_counts['mp']['ocr_started'],0)
            self.assertEqual(m.tick(self.app,self.config,1,12)['mp'],('MP','— - —'))

    def test_disabled_experiment_preserves_original_path_and_never_builds_candidate(self):
        with patch('vital_monitor.tahoma_active',return_value=False),patch(
                'vital_monitor.threading.Thread') as worker,patch(
                'vital_monitor.endpoint_fraction_for_bar') as endpoint:
            values=self.tick(10)
        self.assertEqual(values['mp'],('MP','— - ~26%'))
        endpoint.assert_not_called()
        worker.assert_called_once()
        self.assertFalse(self.monitor.endpoint_recovery)

    def test_missing_fill_can_recover_but_unknown_digits_cannot(self):
        m=self.monitor
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.bar_fraction',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker:
            self.assertEqual(self.tick(10)['mp'],('MP','58/187 - 31%'))
            self.assertIsNone(m.sample[1]['mp'])
            self.assertNotIn('mp',m.latest)
            self.assertEqual(m.scheduler_counts['mp']['missing_fill_frames'],1)
            self.assertEqual(m.scheduler_counts['mp']['endpoint_recovered_frames'],1)
            worker.assert_not_called()
            blank=self.frame.copy()
            blank[:,73:173][blank[:,73:173,0]>=140]=0
            self.assertEqual(self.tick(10.25,blank)['mp'],('MP','— - —'))
            self.assertFalse(m.endpoint_recovery)

    def test_existing_verified_native_and_original_ocr_cache_take_precedence(self):
        m=self.monitor
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.vital_candidate',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker,patch(
                'vital_monitor.bar_fraction',return_value=76/246),patch(
                'vital_monitor.endpoint_fraction_for_bar') as endpoint:
            self.assertEqual(self.tick(10)['mp'],('MP','58/187 - 31%'))
            endpoint.assert_not_called()
            worker.assert_not_called()
        m.clear_evidence()
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.vital_candidate',return_value=None),patch(
                'vital_monitor.threading.Thread'):
            self.tick(10.25)
            # Simulate an already in-flight result for the original fill
            # arriving on the same capture. It remains authoritative.
            stamp,_,fraction,signature=m.latest['mp']
            m.numbers.put((self.key,stamp,'mp',signature,fraction,(49,187)))
            values=m.tick(self.app,self.config,1,10.3)
            self.assertEqual(values['mp'],('MP','49/187 - 26%'))
            self.assertEqual(m.scheduler_gates['mp'],'cached_verified')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['mp'],'ocr_cache')

    def test_endpoint_estimate_never_accepts_mismatched_digits(self):
        m=self.monitor
        _,_,bar=sample(3)
        self.assertIsNone(m.endpoint_pair_for('mp',bar,.7,.2))
        self.assertIsNone(m.endpoint_pair_for('mp',bar,.31,.31))
        self.assertEqual(m.endpoint_pair_for('mp',bar,.31,.2),(58,187))
        self.assertIsNone(m.endpoint_pair_for('mp',np.zeros_like(bar),.31,.2))

    def test_missing_fill_reuses_only_exact_current_geometry(self):
        from vital_digits import luminance_mask_reader
        m=self.monitor
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.bar_fraction',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker,patch(
                'vital_monitor.luminance_mask_reader',wraps=luminance_mask_reader) as reader:
            for stamp in (10,10.25,10.5):
                self.assertEqual(self.tick(stamp,self.frame.copy())['mp'],('MP','58/187 - 31%'))
            self.assertEqual(reader.call_count,1)
            self.assertNotIn('mp',m.latest)
            self.assertNotIn('mp',m.native_attempts)
            self.assertIsNone(m.signature_attempts['mp'][1])
            # Changed centre digits must be decoded again, even if the
            # full-track colour endpoint remains unchanged.
            blank=self.frame.copy()
            blank[:,73:173][blank[:,73:173,0]>=140]=0
            self.assertEqual(self.tick(10.75,blank)['mp'],('MP','— - —'))
            self.assertEqual(reader.call_count,2)
            self.assertEqual(self.tick(11,blank.copy())['mp'],('MP','— - —'))
            self.assertEqual(reader.call_count,2)
            # An endpoint abstention retires the geometry; no missing-fill
            # OCR work or previous display state can survive the transition.
            self.assertEqual(self.tick(11.25,np.zeros_like(blank))['mp'],('MP','— - —'))
            self.assertNotIn('mp',m.native_geometry_attempts)
            self.assertNotIn('mp',m.signature_attempts)
            self.assertEqual(self.tick(11.5)['mp'],('MP','58/187 - 31%'))
            self.assertEqual(reader.call_count,3)
            worker.assert_not_called()

    def test_missing_fill_diagnostics_share_current_crop_and_threshold_reader(self):
        from vital_digits import luminance_mask_reader,native_miss_evidence
        from vital_monitor import numeric_crop
        from PIL import Image
        m=self.monitor;self.app.ocr_evidence=Mock()
        # A blank production fill is simulated to isolate the missing-fill
        # path; actual native digit and paired endpoint geometry are used.
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.bar_fraction',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker,patch(
                'vital_monitor.numeric_crop',wraps=numeric_crop) as crop,patch(
                'vital_monitor.luminance_mask_reader',wraps=luminance_mask_reader) as reader:
            for stamp in (10,10.25):
                self.assertEqual(self.tick(stamp,self.frame.copy())['mp'],('MP','58/187 - 31%'))
            self.assertEqual(crop.call_count,2)
            self.assertEqual(reader.call_count,1)
            self.assertEqual(m.scheduler_counts['mp']['endpoint_recovered_frames'],2)
            report=m.native_miss_report()['missing_fill']['mp']['numeric_comparison']
            expected=native_miss_evidence(np.asarray(Image.fromarray(numeric_crop(
                self.frame,self.config['vitals']['bars']['mp'])).convert('L')),None)
            self.assertEqual(report,expected)
            # A changed owned centre must not share old threshold geometry.
            blank=self.frame.copy()
            blank[:,73:173][blank[:,73:173,0]>=140]=0
            self.assertEqual(self.tick(10.5,blank)['mp'],('MP','— - —'))
            self.assertEqual(reader.call_count,2)
            report=m.native_miss_report()['missing_fill']['mp']['numeric_comparison']
            self.assertNotEqual(report,expected)
            self.assertEqual(crop.call_count,3)
            worker.assert_not_called()

    def test_first_display_counts_exclude_superseded_frames_and_repeated_ticks(self):
        m=self.monitor
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.vital_candidate',return_value=None),patch(
                'vital_monitor.threading.Thread'):
            # Two accepted captures are drained in one tick; only the
            # newest reaches the monitor's output.
            m.frames.put((self.key,10,self.frame.copy()))
            self.assertEqual(self.tick(10.25)['mp'],('MP','58/187 - 31%'))
            m.tick(self.app,self.config,1,10.3)
            report=m.scheduler_report()
            self.assertEqual(report['capture']['accepted'],2)
            self.assertEqual(report['bars']['mp']['endpoint_recovered_frames'],2)
            self.assertEqual(report['first_displayed_captures'],1)
            self.assertEqual(report['first_display_sources']['mp']['native_endpoint'],1)
            self.assertEqual(sum(report['first_display_sources']['hp'].values()),0)
            # Later original-fill OCR wins but must not count a second
            # first display for an already returned capture.
            stamp,_,fraction,signature=m.latest['mp']
            m.numbers.put((self.key,stamp,'mp',signature,fraction,(49,187)))
            self.assertEqual(m.tick(self.app,self.config,1,10.4)['mp'],('MP','49/187 - 26%'))
            self.assertEqual(m.scheduler_report()['first_display_sources']['mp']['ocr_cache'],0)
            self.assertEqual(self.tick(10.5)['mp'],('MP','49/187 - 26%'))
            self.assertEqual(m.scheduler_report()['first_display_sources']['mp']['ocr_cache'],1)
            m.tick(self.app,self.config,1,12.5)
            m.frames.put((self.key,12.6,None))
            m.tick(self.app,self.config,1,12.6)
            report=m.scheduler_report()
            self.assertEqual(report['first_displayed_captures'],2)
            self.assertEqual(sum(report['first_display_sources']['mp'].values()),2)
            report['first_display_sources']['mp']['native_endpoint']=999
            self.assertEqual(m.scheduler_report()['first_display_sources']['mp']['native_endpoint'],1)

    def test_changed_fill_shares_masks_and_endpoint_with_diagnostics(self):
        from vitals import _fill_colour_channels,_fill_profile_mask,paired_endpoint_fraction,_fixed_endpoint_fraction,fill_colour_evidence
        from collections import Counter
        from vital_monitor import crop_bar
        m=self.monitor;self.app.ocr_evidence=Mock()
        expected=fill_colour_evidence(crop_bar(self.frame,self.config['vitals']['bars']['mp']),'mp')
        with patch('vital_monitor.tahoma_active',return_value=True),patch(
                'vital_monitor.vital_candidate',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker,patch(
                'vitals._fill_colour_channels',wraps=_fill_colour_channels) as channels,patch(
                'vitals._fill_profile_mask',wraps=_fill_profile_mask) as masks,patch(
                'vitals._fixed_endpoint_fraction',wraps=_fixed_endpoint_fraction) as endpoint:
            self.assertEqual(self.tick(10)['mp'],('MP','58/187 - 31%'))
            self.assertEqual(channels.call_count,1)
            self.assertEqual(masks.call_count,3)
            endpoint.assert_called_once()
            self.assertEqual(m.native_miss_report()['bars']['mp']['fill_colour_comparison'],expected)
            self.assertEqual(self.tick(10.25,self.frame.copy())['mp'],('MP','58/187 - 31%'))
            self.assertEqual(channels.call_count,1)
            self.assertEqual(masks.call_count,3)
            endpoint.assert_called_once()
            changed=self.frame.copy();changed[1:3,76:77]=(0,0,180)
            expected_changed=fill_colour_evidence(crop_bar(changed,self.config['vitals']['bars']['mp']),'mp')
            # Exclude the standalone expected-report preparation from counters.
            channels.reset_mock();masks.reset_mock();endpoint.reset_mock()
            self.assertEqual(self.tick(10.5,changed)['mp'],('MP','58/187 - 31%'))
            channels.assert_called_once()
            self.assertEqual(masks.call_count,3)
            self.assertEqual(len(Counter(call.args[1] for call in masks.call_args_list)),3)
            endpoint.assert_called_once()
            self.assertEqual(m.native_miss_report()['bars']['mp']['fill_colour_comparison'],expected_changed)
            self.assertEqual(m.readings['mp'],(77/246,(58,187)))
            worker.assert_not_called()

    def test_endpoint_shares_one_current_raw_identity_with_native_and_missing_diagnostics(self):
        for missing in (False,True):
            self.setUp()
            m=self.monitor;self.app.ocr_evidence=Mock()
            production=None if missing else 65/246
            with self.subTest(missing=missing),patch('vital_monitor.tahoma_active',return_value=True),patch(
                    'vital_monitor.vital_candidate',return_value=None),patch(
                    'vital_monitor.bar_fraction',return_value=production),patch(
                    'vital_monitor.threading.Thread') as worker,patch.object(
                    m,'crop_identity',wraps=m.crop_identity) as identity:
                for i,stamp in enumerate((10,10.25),1):
                    self.assertEqual(self.tick(stamp,self.frame.copy())['mp'],('MP','58/187 - 31%'))
                    self.assertEqual(identity.call_count,i)
                changed=self.frame.copy()
                changed[:,73:173][changed[:,73:173,0]>=140]=0
                self.tick(10.5,changed)
                self.assertEqual(identity.call_count,3)
                self.assertFalse(m.endpoint_recovery)
                self.assertEqual(self.tick(10.75)['mp'],('MP','58/187 - 31%'))
                self.assertEqual(identity.call_count,4)
                if missing:worker.assert_not_called()

    def test_experiment_toggle_and_policy_revision_reject_old_endpoint_and_ocr(self):
        from session_pause import PauseGate
        m=self.monitor;gate=PauseGate()
        self.app.pause_gate=gate
        with patch('vital_monitor.tahoma_active',return_value=True) as active,patch(
                'vital_monitor.vital_candidate',return_value=None),patch(
                'vital_monitor.threading.Thread') as worker:
            self.assertEqual(self.tick(10)['mp'],('MP','58/187 - 31%'))
            old_key=self.key
            stamp,_,fraction,signature=m.latest['mp']
            active.return_value=False
            self.assertEqual(m.tick(self.app,self.config,1,10.1)['mp'],('MP','— - ~26%'))
            self.assertEqual(m.scheduler_gates['mp'],'submitted')
            self.assertIn('mp',m.ocr_busy)
            active.return_value=True
            self.assertEqual(m.tick(self.app,self.config,1,10.2)['mp'],('MP','58/187 - 31%'))
            # A focus-policy revision invalidates both current rescue and
            # an outstanding OCR result from the previous capture key.
            gate.set_focus_policy(True)
            m.frames.put((old_key,10.25,self.frame.copy()))
            m.numbers.put((old_key,stamp,'mp',signature,fraction,(49,187)))
            self.assertEqual(m.tick(self.app,self.config,1,10.3)['mp'],('MP','— - —'))
            self.assertFalse(m.endpoint_recovery)
            self.assertFalse(m.cache['mp'])
            self.assertNotIn('mp',m.ocr_busy)
            self.assertEqual(m.capture_counts['stale'],1)
            self.assertEqual(m.scheduler_counts['mp']['ocr_stale'],1)
            self.key=(1,1,1,TARGET.hwnd,TARGET.pid)
            m.next_capture=100
            self.assertEqual(self.tick(10.5)['mp'],('MP','58/187 - 31%'))
            self.assertEqual(m.display_sources['mp'],'native_endpoint')
            # Manual farming pause must not invalidate the vital policy.
            gate.toggle()
            self.assertEqual(self.tick(10.75)['mp'],('MP','58/187 - 31%'))
            self.assertEqual(m.key,self.key)
            self.assertEqual(m.scheduler_counts['mp']['ocr_started'],1)
