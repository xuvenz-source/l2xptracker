"""Manual farming pause must not freeze the independent HP/MP feed."""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from session_pause import PauseGate
from vital_monitor import VitalMonitor
from leveling import binding_for
from test_v06 import TARGET,REG

class LiveVitalsPauseTests(unittest.TestCase):
    def test_manual_pause_invalidates_only_farming_capture(self):
        gate=PauseGate()
        _,chat_revision,_=gate.capture_policy()
        vital_revision,_=gate.vital_policy()
        gate.toggle()
        with gate.lock:
            self.assertFalse(gate.accepts(chat_revision))
            self.assertTrue(gate.accepts_vital(vital_revision))
        gate.toggle()
        with gate.lock:
            self.assertFalse(gate.accepts(chat_revision))
            self.assertTrue(gate.accepts_vital(vital_revision))
        gate.set_focus_policy(True)
        with gate.lock:self.assertFalse(gate.accepts_vital(vital_revision))
        revision,focus=gate.vital_policy()
        self.assertTrue(focus)
        gate.toggle()
        gate.replace_binding(TARGET,REG)
        with gate.lock:self.assertFalse(gate.accepts_vital(revision))

    def test_both_bars_keep_updating_while_paused_and_stop_on_session_end(self):
        a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1;a.pause_gate=PauseGate()
        a.pause_gate.toggle()
        m=VitalMonitor()
        config={'binding':binding_for(TARGET),'vitals':{'frame':REG,'bars':{
            'hp':dict(top=2,left=0,width=100,height=10),
            'mp':dict(top=14,left=0,width=100,height=10)}}}
        rgb=np.zeros((26,100,3),np.uint8)
        rgb[2:12,:80]=(180,20,20);rgb[14:24,:40]=(20,20,180)
        changed=np.zeros_like(rgb)
        changed[2:12,:60]=(180,20,20);changed[14:24,:20]=(20,20,180)
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.recognise_vital_pair',return_value=None),patch('vital_monitor.tahoma_active',return_value=False):
            m.tick(a,config,1,10)
            worker.assert_called_once()
            key=m.key
            self.assertIsNotNone(key)
            m.frames.put((key,10.1,rgb))
            m.tick(a,config,1,10.1)
            self.assertEqual(m.readings,{'hp':(.8,None),'mp':(.4,None)})
            m.frames.put((key,10.4,changed))
            m.tick(a,config,1,10.4)
            self.assertEqual(m.readings,{'hp':(.6,None),'mp':(.2,None)})
            a.pause_gate.toggle()
            m.tick(a,config,1,10.5)
            self.assertEqual(m.key,key)
            self.assertEqual(m.readings,{'hp':(.6,None),'mp':(.2,None)})
            a.running=False
            m.tick(a,config,1,10.6)
            self.assertIsNone(m.key)
            self.assertEqual(m.readings,{'hp':(None,None),'mp':(None,None)})

    def test_native_suppression_fences_old_workers_and_resumes_immediately(self):
        a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1;a.pause_gate=PauseGate()
        m=VitalMonitor();m.character_invalidator=Mock()
        config={'binding':binding_for(TARGET),'vitals':{'frame':REG,'bars':{}}}
        with patch('vital_monitor.threading.Thread') as worker:
            m.tick(a,config,1,10)
            original=m.key
            m.sample=(10,{'hp':.8,'mp':.4})
            m.tick(a,config,1,10.1,native_covered=True)
            self.assertIsNone(m.key);self.assertIsNone(m.sample)
            self.assertEqual(m.readings,{'hp':(None,None),'mp':(None,None)})
            m.frames.put((original,10.1,None))
            m.tick(a,config,1,10.2,native_covered=True)
            worker.assert_called_once()
            self.assertFalse(m.capture_busy)
            m.tick(a,config,1,10.21)
            self.assertNotEqual(m.key,original)
            self.assertEqual(worker.call_count,2)
            m.frames.put((original,10.3,None))
            m.tick(a,config,1,10.3)
            self.assertEqual(m.capture_counts['stale'],2)
            self.assertEqual(m.scheduler_report()['native_desktop_suppression']['ticks'],2)

    def test_manual_pause_overrides_native_suppression(self):
        a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1;a.pause_gate=PauseGate()
        a.pause_gate.toggle()
        m=VitalMonitor()
        config={'binding':binding_for(TARGET),'vitals':{'frame':REG,'bars':{}}}
        with patch('vital_monitor.threading.Thread') as worker:
            m.tick(a,config,1,10,native_covered=True)
            worker.assert_called_once()
            self.assertIsNotNone(m.key)
            self.assertFalse(m.desktop_suppressed)

    def test_selection_binding_change_and_stale_capture_clear_readings(self):
        a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1;a.pause_gate=PauseGate()
        a.pause_gate.toggle()
        m=VitalMonitor()
        config={'binding':binding_for(TARGET),'vitals':{'frame':REG,'bars':{}}}
        with patch('vital_monitor.threading.Thread'):
            m.tick(a,config,1,10)
            key=m.key
            m.sample=(10,{'hp':.8,'mp':.4})
            self.assertEqual(m.tick(a,config,1,10.1)['hp'],('HP','— - ~80%'))
            self.assertEqual(m.tick(a,config,1,12)['hp'],('HP','— - —'))
            a.selecting=True
            m.tick(a,config,1,12.1)
            self.assertIsNone(m.key)
            a.selecting=False
            a.pause_gate.replace_binding(TARGET,REG)
            m.frames.put((key,12.2,np.zeros((26,30,3),np.uint8)))
            m.tick(a,config,1,12.2)
            self.assertNotEqual(m.key,key)
            self.assertIsNone(m.sample)

    def test_old_frame_cannot_reappear_after_selection_with_same_capture_key(self):
        a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1;a.pause_gate=PauseGate()
        m=VitalMonitor()
        config={'binding':binding_for(TARGET),'vitals':{'frame':REG,'bars':{
            'hp':dict(top=2,left=0,width=100,height=10)}}}
        frame=np.zeros((16,100,3),np.uint8);frame[2:12,:80]=(180,20,20)
        with patch('vital_monitor.threading.Thread'),patch('vital_monitor.recognise_vital_pair',return_value=None),patch('vital_monitor.tahoma_active',return_value=False):
            m.tick(a,config,1,10)
            key=m.key
            a.selecting=True;m.tick(a,config,1,10.1)
            a.selecting=False
            m.frames.put((key,10,frame))
            m.tick(a,config,1,10.2)
            self.assertEqual(m.key,key)
            self.assertIsNone(m.sample)
            self.assertEqual(m.readings['hp'],(None,None))
            m.frames.put((key,10.3,frame))
            m.tick(a,config,1,10.3)
            self.assertEqual(m.readings['hp'],(.8,None))
            a.pause_gate.toggle()
            m.tick(a,config,1,10.4)
            self.assertEqual(m.readings['hp'],(.8,None))
