"""Reproduce 370/370 native miss from user-supplied WebP, not training.

Only thresholded centre number masks; uploaded image may be compressed.
Do not promote screenshot-derived variants to exact native authority.
"""
import base64,zlib,unittest
from unittest.mock import Mock,patch
import numpy as np
from vital_digits import native_miss_evidence,recognise_vital_gray
from vital_monitor import VitalMonitor
from leveling import binding_for
from test_v06 import TARGET

CASES=(
    ('hp','370/370','eJzlklEKwDAIQ5Pc/9D7qO3USan73ALVlocJSIF/SJK1cYE1gCXn4ucR6VCj23PH2zk2fhs7q8kZeUOcE4olRFe8pbybbFTzNxmulhmZ9/zDavT0rHknRH4VWH+X3PMv6gLf8QDC'),
    ('mp','367/367','eJzlkUsSwCAIQ0nuf2g30IKFqThdWRZ+eAPBKPKPIGknvVoCL3xdwordSt+z5m0dVwi4dMI3NKADRk/uveStoAQP5mfM/AON57g53+iPXKPmHRH1mYhWXD9f8BNjALhRALk='),
)
def gray_for(data):
    levels=np.frombuffer(zlib.decompress(base64.b64decode(data)),np.uint8).reshape(12,100)
    return np.array([0,140,175],np.uint8)[levels]

class VitalMissEvidenceTests(unittest.TestCase):
    def test_uploaded_screenshot_exposes_unknown_native_shapes(self):
        for kind,label,data in CASES:
            with self.subTest(bar=kind,expected=label):
                gray=gray_for(data)
                self.assertIsNone(recognise_vital_gray(gray,1.))
                evidence=native_miss_evidence(gray,1.)
                self.assertEqual((evidence['height'],evidence['width']),(12,100))
                self.assertTrue(any(t['unknown_glyphs'] for t in evidence['thresholds']))
                for t in evidence['thresholds']:
                    mask=np.unpackbits(np.frombuffer(bytes.fromhex(t['packed_hex']),np.uint8),count=1200).reshape(12,100).astype(bool)
                    self.assertTrue(np.array_equal(mask,gray>=t['threshold']))

    def test_collection_is_opt_in_bounded_and_detached(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False)
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.next_capture=100
        frame=np.zeros((12,246,3),np.uint8)
        frame[:,73:173]=gray_for(CASES[0][2])[:,:,None]
        a.ocr_evidence=Mock();m.ocr_busy={'hp'}
        with patch('vital_monitor.bar_fraction',return_value=1.),patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.threading.Thread'),patch('vital_monitor.native_miss_evidence',wraps=native_miss_evidence) as collect:
            for stamp in (10.,10.25):
                m.frames.put((key,stamp,frame));values=m.tick(a,config,1,stamp)
            self.assertEqual(values['hp'],('HP','— - ~100%'))
            self.assertEqual(collect.call_count,1)
            report=m.native_miss_report()
            self.assertEqual(set(report['bars']),{'hp'})
            report['bars'].clear()
            self.assertEqual(set(m.native_miss_report()['bars']),{'hp'})
            a.ocr_evidence=None
            m.tick(a,config,1,10.5)
            self.assertEqual(m.native_miss_report()['bars'],{})
        self.assertEqual(native_miss_evidence(np.zeros((29,100),np.uint8),1.),None)

    def test_manual_report_contains_only_detached_threshold_evidence(self):
        from diagnostic_ui import DiagnosticActions
        app=DiagnosticActions();app.player=Mock()
        m=VitalMonitor();app.player.vital_monitor=m
        m.native_misses['hp']=native_miss_evidence(gray_for(CASES[0][2]),1.)
        with patch('diagnostic_ui.tahoma_report',return_value={}),patch('status_telemetry.working_set',return_value=None):
            report=app.build_tahoma_report(include_resources=False)
        self.assertEqual(report['vital_native_misses'],m.native_miss_report())
        self.assertNotIn('rgb',report['vital_native_misses']['bars']['hp'])

    def test_history_is_bounded_and_deduplicates_exact_mask_pairs(self):
        from vital_monitor import MISS_HISTORY_LIMIT
        m=VitalMonitor()
        gray=gray_for(CASES[0][2])
        rgb=np.repeat(gray[:,:,None],3,axis=2)
        for i in range(MISS_HISTORY_LIMIT+2):
            changed=gray.copy();changed[0,i]=140
            frame=np.repeat(changed[:,:,None],3,axis=2)
            m.record_native_miss('hp',frame,changed,1.)
            m.record_native_miss('hp',frame,changed,1.)
        report=m.native_miss_report()
        self.assertEqual(report['capacity_per_bar'],MISS_HISTORY_LIMIT)
        self.assertEqual(len(report['history']['hp']),MISS_HISTORY_LIMIT)
        self.assertEqual(report['bars']['hp'],report['history']['hp'][-1])
        self.assertNotIn('mp',report['history'])
        report['history']['hp'][0].clear()
        self.assertTrue(m.native_miss_report()['history']['hp'][0])
        m.clear_native_misses()
        self.assertEqual(m.native_miss_report()['history'],{})

    def test_collection_started_on_cached_native_miss_records_current_pixels(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate.vital_policy.return_value=(0,False)
        a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.next_capture=100
        frame=np.zeros((12,246,3),np.uint8)
        frame[:,73:173]=gray_for(CASES[0][2])[:,:,None]
        m.ocr_busy={'hp'}
        with patch('vital_monitor.bar_fraction',return_value=1.),patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.threading.Thread'),patch('vital_monitor.recognise_vital_pair',return_value=None) as native:
            m.frames.put((key,10.,frame));m.tick(a,config,1,10.)
            self.assertEqual(m.native_miss_report()['bars'],{})
            a.ocr_evidence=Mock()
            m.frames.put((key,10.25,frame));m.tick(a,config,1,10.25)
            self.assertEqual(native.call_count,1)
            self.assertIn('hp',m.native_miss_report()['history'])
            a.ocr_evidence=None
            m.tick(a,config,1,10.5)
            self.assertEqual(m.native_miss_report()['history'],{})

    def test_neutral_evidence_distinguishes_same_luminance_different_colour(self):
        m=VitalMonitor()
        gray=gray_for(CASES[0][2])
        first=np.repeat(gray[:,:,None],3,axis=2)
        second=first.copy()
        # Exact PIL L of (240,100,83) rounds to 140, but colour spread is large.
        pos=np.argwhere(gray==140)[0]
        y,x=map(int,pos)
        second[y,x]=(240,100,83)
        from PIL import Image
        np.testing.assert_array_equal(np.asarray(Image.fromarray(second).convert('L')),gray)
        m.record_native_miss('hp',first,gray,1.)
        m.record_native_miss('hp',second,gray,1.)
        history=m.native_miss_report()['history']['hp']
        self.assertEqual(len(history),2)
        self.assertEqual(history[0]['thresholds'],history[1]['thresholds'])
        self.assertNotEqual(history[0]['neutral_comparison']['thresholds'],history[1]['neutral_comparison']['thresholds'])

    def test_identical_threshold_masks_unpack_once_but_use_both_decoders(self):
        from vital_digits import _native_mask_pair
        bits=np.packbits(np.ones((12,100),bool)).tobytes()
        _native_mask_pair.cache_clear()
        self.addCleanup(_native_mask_pair.cache_clear)
        with patch('vital_digits.np.unpackbits',wraps=np.unpackbits) as unpack,patch('vital_digits.decode',side_effect=[(50,100),(51,100)]) as read:
            self.assertIsNone(_native_mask_pair(12,100,bits,bits))
            self.assertEqual(unpack.call_count,1)
            self.assertEqual(read.call_count,2)
            self.assertIs(read.call_args_list[0].args[0],read.call_args_list[1].args[0])
            self.assertEqual([c.args[1] for c in read.call_args_list],[140,175])

    def test_miss_diagnostics_only_decode_thresholds_that_can_be_valid(self):
        from vital_digits import decode
        from test_native_vital_1536 import CASES as earlier
        from test_native_vital_1633 import CASES as final
        for _,current,maximum,fraction,data in (*earlier,*final):
            gray=gray_for(data)
            edge=gray.copy();edge[0,0]=255
            unknown=np.zeros_like(gray);unknown[2:5,48:50]=255
            for sample in (gray,edge,unknown,np.zeros_like(gray),gray[:,::-1]):
                expected=[decode(sample>=t,t) for t in (140,175)]
                with patch('vital_digits.decode',wraps=decode) as read:
                    report=native_miss_evidence(sample,fraction)
                self.assertEqual([t['decoded_pair'] for t in report['thresholds']],
                                 [list(p) if p is not None else None for p in expected])
                viable=sum(t['reason'] not in ('geometry','edge_pixels','unknown_glyph') for t in report['thresholds'])
                self.assertEqual(read.call_count,viable)

    def test_native_repeat_preserves_first_timestamp_when_nonink_rgb_changes(self):
        from datetime import datetime,timezone,timedelta
        from vital_monitor import MISS_OBSERVATION_REFRESH
        m=VitalMonitor()
        gray=gray_for(CASES[0][2])
        rgb=np.repeat(gray[:,:,None],3,axis=2)
        changed=gray.copy()
        y,x=map(int,np.argwhere(gray==0)[0])
        changed[y,x]=1
        changed_rgb=np.repeat(changed[:,:,None],3,axis=2)
        start=datetime(2026,12,6,14,0,tzinfo=timezone.utc)
        with patch('vital_monitor.datetime') as clock:
            clock.now.return_value=start
            m.record_native_miss('hp',rgb,gray,1.,now=10.)
            original=m.native_miss_report()['history']['hp'][0]
            clock.now.return_value=start+timedelta(seconds=1)
            m.record_native_miss('hp',changed_rgb,changed,1.,now=11.)
            self.assertEqual(m.native_miss_report()['history']['hp'],[original])
            clock.now.return_value=start+timedelta(seconds=MISS_OBSERVATION_REFRESH)
            m.record_native_miss('hp',changed_rgb,changed,1.,now=10.+MISS_OBSERVATION_REFRESH)
            updated=m.native_miss_report()['history']['hp']
            self.assertEqual(len(updated),1)
            self.assertEqual(updated[0]['last_observed_at'],clock.now.return_value.isoformat())
            self.assertEqual({k:v for k,v in updated[0].items() if k!='last_observed_at'},original)
            clock.now.return_value=start+timedelta(seconds=2*MISS_OBSERVATION_REFRESH)
            m.record_native_miss('hp',rgb,gray,1.)
            self.assertEqual(m.native_miss_report()['history']['hp'],updated)

    def test_native_miss_identity_keeps_full_fill_geometry(self):
        m=VitalMonitor()
        gray=gray_for(CASES[0][2])
        rgb=np.repeat(gray[:,:,None],3,axis=2)
        # Both fill tracks have 1300 pixels and identical all-zero packed
        # masks, but they are different geometries and not one observation.
        first=np.zeros((10,130,3),np.uint8)
        second=np.zeros((13,100,3),np.uint8)
        self.assertTrue(m.record_native_miss('hp',rgb,gray,.5,fill_bar=first))
        self.assertTrue(m.record_native_miss('hp',rgb,gray,.5,fill_bar=second))
        history=m.native_miss_report()['history']['hp']
        self.assertEqual(len(history),2)
        fills=[row['fill_colour_comparison'] for row in history]
        self.assertEqual([(f['height'],f['width']) for f in fills],[(10,130),(13,100)])
        self.assertEqual([p['packed_hex'] for p in fills[0]['profiles']],
                         [p['packed_hex'] for p in fills[1]['profiles']])
        self.assertTrue(m.record_native_miss('hp',rgb,gray,.5,fill_bar=first))
        self.assertEqual(len(m.native_miss_report()['history']['hp']),2)
