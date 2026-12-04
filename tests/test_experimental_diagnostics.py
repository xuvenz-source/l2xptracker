import unittest
from unittest.mock import patch,Mock
import numpy as np
import experimental_tahoma as tahoma
from benchmark_recognition import classify,replay,UNLABELLED
from vital_monitor import VitalMonitor
from leveling import binding_for
from session_pause import PauseGate
from test_v06 import TARGET
from test_vital_digits import sample

class ExperimentalDiagnosticsTests(unittest.TestCase):
    def test_switch_persists_and_report_is_aggregate(self):
        with patch.object(tahoma,'_active',True),patch.object(tahoma,'ENABLED',True),patch.object(tahoma,'write_preference') as save:
            tahoma.set_active(False);self.assertFalse(tahoma.active())
            save.assert_called_once_with('experimental_tahoma_enabled',False)
            r=tahoma.report();self.assertFalse(r['active']);self.assertIn('counts',r)
            self.assertNotIn('screenshots',r)
            self.assertIn('paired_glyph_geometry',r)
    def test_failed_save_keeps_previous_state(self):
        with patch.object(tahoma,'_active',True),patch.object(tahoma,'write_preference',side_effect=OSError):
            with self.assertRaises(OSError):tahoma.set_active(False)
            self.assertTrue(tahoma._active)
    def test_benchmark_categories(self):
        self.assertEqual(classify(None,None),'correct_reject')
        self.assertEqual(classify(7,None),'false_accept')
        self.assertEqual(classify(7,UNLABELLED),'unlabelled_candidate')
        r=replay([((1,),1),((2,),None)],lambda x:None,lambda x:x,1)
        self.assertEqual(r['outcomes']['combined'],{'correct':1,'new_candidate':2,'false_accept':1})
    def test_native_reuse_and_invalidate(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10),'mp':dict(left=0,top=14,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.next_capture=20
        frame=np.zeros((25,246,3),np.uint8);frame[:12,73:173]=sample(2)[2];frame[13:25,73:173]=sample(3)[2]
        with patch('vital_monitor.bar_fraction',side_effect=[.89,.31,.89,.31,.89,.31]),patch('vital_monitor.recognise_vital_pair',side_effect=[(449,505),(58,187),None,(58,187)]) as native,patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.threading.Thread'):
            for stamp in (10,10.25):
                m.frames.put((key,stamp,frame));m.tick(a,config,1,stamp)
            self.assertEqual(native.call_count,2)
            m.clear_evidence()
            m.frames.put((key,10.5,frame));m.tick(a,config,1,10.5)
            self.assertEqual(native.call_count,4)
