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
