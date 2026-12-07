"""Regression masks from three supplied compact player-frame screenshots.

Only thresholded numerical crops are stored. No background or player name.
The first frame supplies the slash; other frames verify distinct values.
"""
import base64,zlib,unittest
from unittest.mock import Mock,patch
import numpy as np
from vital_digits import recognise_vital_pair,decode,LOOKUP
from vital_monitor import VitalMonitor
from leveling import binding_for
from test_v06 import TARGET

SAMPLES=[
("505/505",1.0,"eJzlkksOwCAIBX1z/0P3a6FGrOyalgWIExljLOUfAWirglu/7jzwecVZxbGmQQOedtSBkaPD5x1gs7D+2op5ztNcGpdj/i6HP4/vXe7zjKS+r/3NvUpj/sVYAPxYANg="),
("187/187",1.0,"eJzlkVsOgCAMBNm5/6HVWA2FgilfRpvAkk7C8CjlHyXOBCywjh54orjnerQR8GXHcXJNHBVPO/bAN7rrtDztQMR7D/mCw60CR8df5hCy8G90/eyIf7E2wLAAuA=="),
("449/505",.8902439024,"eJzlkkEOwCAIBGH+/+gmKso2TRNsemjKZd2oDKBmfwlEIbyHbwsH8TUEWVnQ6TtC9oqIqN9uGWFeYbD6a4w1ywLiVOKcN/mMNFWEQC8s9DLTQ0a+MtTF5vyYzLIQjui0g4X+O9t4j8/EAfrFANk="),
("58/187",.3089430894,"eJzlklEKwCAMQ5Pc/9DbsC3t/Fp1MFhBA1F8mBb4T0miqTkcu+LcJC48RiRVsVT8dP4a4yyyy/AIVHBZbn6Tcy2qvu3/CH8DAzkdYM6qj5h7up/hs0nZsHpnOUY6/LWovl8HmugArA=="),
("505/505",1.0,"eJzlkksOwCAIBX1z/0P3a6FGrOyalgWIExljLOUfAWirglu/7jzwecVZxbGmQQOedtSBkaPD5x1gs7D+2op5ztNcGpdj/i6HP4/vXe7zjKS+r/3NvUpj/sVYAPxYANg="),
("91/187",.4756097561,"eJzlkksOgDAIRJl3/0NLDETBHYaNTtJO+aRTKGb/AXCySI+KHXHIxIFErNyvAyXOPWNJwyEtaThR/RMRULmiMuK9Rn9317BHnQNklxc1ckYVLcufDdup1flRHG0RAJY="),
]
def sample(i):
    text,fraction,data=SAMPLES[i]
    levels=np.frombuffer(zlib.decompress(base64.b64decode(data)),np.uint8).reshape(12,100)
    rgb=np.repeat(np.array([0,140,175],np.uint8)[levels][:,:,None],3,axis=2)
    return tuple(map(int,text.split('/'))),fraction,rgb

class NativeVitalTests(unittest.TestCase):
    def test_native_screenshot_masks(self):
        for i in range(len(SAMPLES)):
            expected,fraction,rgb=sample(i)
            with self.subTest(text=SAMPLES[i][0]):
                self.assertEqual(recognise_vital_pair(rgb,fraction),expected)
    def test_full_digit_library(self):
        for lookup in LOOKUP.values():self.assertEqual(set(lookup.values()),set('0123456789/'))
    def test_conflicts_clipping_and_bad_fill(self):
        expected,fraction,rgb=sample(2)
        self.assertIsNone(recognise_vital_pair(rgb,.5))
        self.assertIsNone(recognise_vital_pair(rgb,None))
        self.assertIsNone(recognise_vital_pair(np.zeros_like(rgb),fraction))
        broken=rgb.copy();broken[0,50]=255
        self.assertIsNone(recognise_vital_pair(broken,fraction))
        # Keep the low-threshold glyph intact but corrupt the high read.
        broken=rgb.copy();y,x=np.argwhere(broken[:,:,0]==175)[0];broken[y,x]=140
        self.assertIsNone(recognise_vital_pair(broken,fraction))
    def test_native_read_bypasses_busy_ocr(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10),'mp':dict(left=0,top=14,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.ocr_busy={'hp','mp'}
        frame=np.zeros((25,246,3),np.uint8)
        frame[:12,73:173]=sample(2)[2];frame[13:25,73:173]=sample(3)[2]
        m.frames.put((key,10,frame));m.next_capture=20
        with patch('vital_monitor.bar_fraction',side_effect=[sample(2)[1],sample(3)[1]]),patch('vital_monitor.threading.Thread') as worker:
            values=m.tick(a,config,1,10)
        self.assertEqual(values['hp'],('HP','449/505 - 89%'))
        self.assertEqual(values['mp'],('MP','58/187 - 31%'))
        worker.assert_not_called()
        self.assertEqual(m.tick(a,config,1,12)['hp'],('HP','— - —'))

    def test_shared_gray_decoding_matches_rgb_and_preserves_guards(self):
        from PIL import Image
        from vital_digits import recognise_vital_gray
        for i in range(len(SAMPLES)):
            expected,fraction,rgb=sample(i)
            # Include coloured pixels and a non-contiguous source view.
            wide=np.zeros((12,246,3),np.uint8)
            wide[:,73:173]=rgb
            wide[:,:20]=(180,20,20)
            for bar in (rgb,wide,wide[:,::-1],np.zeros_like(wide)):
                w=bar.shape[1]
                gray=np.asarray(Image.fromarray(bar[:,max(0,w//2-50):min(w,w//2+50)]).convert('L'))
                for fill in (fraction,0.,1.,None):
                    baseline=recognise_vital_pair(bar,fill)
                    self.assertEqual(recognise_vital_pair(bar,fill,gray=gray),baseline)
                    self.assertEqual(recognise_vital_gray(gray,fill),baseline)
                self.assertIsNone(recognise_vital_pair(bar,fraction,gray=gray[:,:-1]))
                self.assertIsNone(recognise_vital_pair(bar,fraction,gray=gray.astype(np.int16)))
        self.assertIsNone(recognise_vital_gray(np.zeros((9,100),np.uint8),.5))
        self.assertIsNone(recognise_vital_gray(np.zeros((12,101),np.uint8),.5))

    def test_monitor_shares_one_current_gray_conversion_on_native_miss(self):
        from PIL import Image
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.ocr_busy={'hp'}
        frame=np.zeros((12,246,3),np.uint8)
        frame[:,73:173]=sample(2)[2]
        m.next_capture=100
        observed=[]
        def native(bar,fraction,*,gray,_exact_for=None):
            observed.append(gray)
            return None
        def provisional(bar,fraction,*,gray,_mask_for):
            self.assertIs(gray,observed[-1])
            self.assertFalse(gray.flags.writeable)
            for threshold in (140,175):
                np.testing.assert_array_equal(_mask_for(threshold),gray>=threshold)
                self.assertIs(_mask_for(threshold),_mask_for(threshold))
            return None
        with patch('vital_monitor.bar_fraction',return_value=.89),patch('vital_monitor.tahoma_active',return_value=True),patch('vital_monitor.recognise_vital_pair',side_effect=native),patch('vital_monitor.vital_candidate',side_effect=provisional),patch('vital_monitor.Image.fromarray',wraps=Image.fromarray) as convert:
            for stamp in (10,10.25):
                m.frames.put((key,stamp,frame.copy()));m.tick(a,config,1,stamp)
            self.assertEqual(convert.call_count,1)
            self.assertEqual(len(observed),1)
            changed=frame.copy();changed[3,123]=(255,255,255)
            m.frames.put((key,10.5,changed));m.tick(a,config,1,10.5)
            self.assertEqual(convert.call_count,2)
            self.assertEqual(len(observed),2)
            self.assertFalse(np.array_equal(observed[0],observed[1]))


    def test_exact_reader_preserves_fill_authority_and_avoids_duplicate_mask_keys(self):
        from vital_digits import exact_pair_reader,exact_native_pair,recognise_vital_gray
        from bundle_06346_0833_replay import mana_cases
        rows=[(expected,gray) for expected,_,_,gray in mana_cases()]
        rows.append((None,np.zeros((12,100),np.uint8)))
        for expected,gray in rows:
            for fraction in (None,0.,.052,1.,expected[0]/expected[1] if expected else .5):
                baseline=recognise_vital_gray(gray,fraction)
                with patch('vital_digits.exact_native_pair',wraps=exact_native_pair) as decode:
                    reader=exact_pair_reader(gray)
                    self.assertEqual(recognise_vital_gray(gray,fraction,_exact_for=reader),baseline)
                    self.assertEqual(reader(),expected)
                    self.assertEqual(reader(),expected)
                    decode.assert_called_once_with(gray)

    def test_monitor_conflict_path_packs_thresholds_once(self):
        from bundle_06346_0833_replay import mana_cases
        from vital_digits import exact_native_pair
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'mp':dict(left=0,top=1,width=100,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.ocr_busy={'mp'}
        m.next_capture=100
        expected,fraction,_,gray=next(mana_cases())
        rgb=np.repeat(gray[:,:,None],3,axis=2)
        with patch('vital_monitor.bar_fraction',return_value=fraction),patch('vital_monitor.tahoma_active',return_value=False),patch('vital_digits.exact_native_pair',wraps=exact_native_pair) as decode:
            m.frames.put((key,10,rgb))
            m.tick(a,config,1,10)
            self.assertTrue(m.native_fill_conflicts['mp'])
            self.assertIsNone(m.native['mp'])
            self.assertIsNone(m.provisional['mp'])
            self.assertEqual(decode.call_count,1)
            m.frames.put((key,10.25,rgb.copy()))
            m.tick(a,config,1,10.25)
            self.assertEqual(decode.call_count,1)


    def test_exact_native_miss_refresh_requires_accepted_capture(self):
        from bundle_06346_0833_replay import mana_cases
        from datetime import datetime,timezone,timedelta
        from vital_monitor import MISS_OBSERVATION_REFRESH
        from vitals import fill_colour_evidence
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False);a.ocr_evidence=object()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'mp':dict(left=0,top=1,width=100,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.ocr_busy={'mp'}
        m.next_capture=1000
        expected,fraction,_,gray=next(mana_cases())
        rgb=np.repeat(gray[:,:,None],3,axis=2)
        start=datetime(2026,12,6,14,0,tzinfo=timezone.utc)
        with patch('vital_monitor.bar_fraction',return_value=fraction),patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.fill_colour_evidence',wraps=fill_colour_evidence) as build,patch('vital_monitor.datetime') as clock:
            clock.now.return_value=start
            m.frames.put((key,10.,rgb))
            m.tick(a,config,1,10.)
            original=m.native_miss_report()['history']['mp'][0]
            build.assert_called_once()
            clock.now.return_value=start+timedelta(seconds=MISS_OBSERVATION_REFRESH)
            # Ticking without an accepted frame cannot renew evidence.
            now=10.+MISS_OBSERVATION_REFRESH
            m.tick(a,config,1,now)
            self.assertEqual(m.native_miss_report()['history']['mp'][0],original)
            # Neither can a stale capture from a different generation.
            m.frames.put(((0,*key[1:]),now,rgb.copy()))
            m.tick(a,config,1,now)
            self.assertEqual(m.native_miss_report()['history']['mp'][0],original)
            m.frames.put((key,now,rgb.copy()))
            m.tick(a,config,1,now)
            build.assert_called_once()
            history=m.native_miss_report()['history']['mp']
            self.assertEqual(len(history),1)
            self.assertEqual(history[0]['last_observed_at'],clock.now.return_value.isoformat())
            self.assertEqual({k:v for k,v in history[0].items() if k!='last_observed_at'},original)

    def test_same_luminance_new_fill_rechecks_authority_without_repacking(self):
        from vital_digits import exact_native_pair
        expected,fraction,rgb=sample(2)
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.ocr_evidence=None;a.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=rgb.shape[1],height=rgb.shape[0]-2)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.ocr_busy={'hp'}
        m.next_capture=100
        wrong=0. if fraction>.1 else 1.
        with patch.object(m,'fraction_for',side_effect=[fraction,wrong,fraction,None,fraction]),patch(
                'vital_monitor.tahoma_active',return_value=False),patch(
                'vital_digits.exact_native_pair',wraps=exact_native_pair) as decode:
            for i,(fill,wanted) in enumerate(((fraction,expected),(wrong,None),(fraction,expected),(None,None),(fraction,expected))):
                stamp=10+i*.25
                m.frames.put((key,stamp,rgb.copy()))
                m.tick(a,config,1,stamp)
                self.assertEqual(m.native.get('hp'),wanted)
                if fill==wrong:self.assertTrue(m.native_fill_conflicts['hp'])
                if fill is None:self.assertNotIn('hp',m.native_geometry_attempts)
                self.assertEqual(decode.call_count,2 if i==4 else 1)
        m.clear_evidence()
        self.assertEqual(m.native_geometry_attempts,{})

    def test_native_geometry_cache_replaces_changed_crop_and_separates_bars(self):
        m=VitalMonitor()
        gray=np.zeros((12,100),np.uint8)
        one=m.native_geometry_for('hp',gray.shape,gray.tobytes())
        again=m.native_geometry_for('hp',gray.shape,gray.copy().tobytes())
        self.assertIs(one[1],again[1])
        self.assertIs(one[2],again[2])
        other=m.native_geometry_for('mp',gray.shape,gray.tobytes())
        self.assertIsNot(one[1],other[1])
        gray[5,50]=255
        changed=m.native_geometry_for('hp',gray.shape,gray.tobytes())
        self.assertIsNot(one[1],changed[1])
        self.assertFalse(one[1](140)[5,50])
        self.assertTrue(changed[1](140)[5,50])
        self.assertEqual(set(m.native_geometry_attempts),{'hp','mp'})
