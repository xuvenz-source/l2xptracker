"""Experimental HP witness remains provisional and never replaces OCR votes."""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from leveling import binding_for
from test_v06 import TARGET
from test_06357_target_vital_pairs import hp
from vital_monitor import VitalMonitor
from vital_pair_witness import provisional_hp_pair
from vitals import bar_fraction


class ObservedHPIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.m=VitalMonitor();self.app=Mock()
        self.app.target=TARGET;self.app.running=True;self.app.selecting=False
        self.app.run_id=1;self.app.ocr_evidence=None
        self.app.pause_gate.vital_policy.return_value=(0,False)
        self.config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=155,height=10)}}}
        self.key=(1,0,1,TARGET.hwnd,TARGET.pid)
        self.m.key=self.key;self.m.next_capture=100
        self.frame=np.zeros((12,155,3),np.uint8)
        self.frame[1:11,:58]=(180,0,0)
        lo,hi=hp();center=self.frame[:,27:127]
        center[lo]=150;center[hi]=200
        self.assertEqual(bar_fraction(self.frame[1:11],'hp'),58/155)

    def tick(self,now,frame=None):
        self.m.frames.put((self.key,now,self.frame.copy() if frame is None else frame))
        return self.m.tick(self.app,self.config,1,now)['hp'][1]

    def test_provisional_uses_actual_masks_and_ocr_remains_authoritative(self):
        m=self.m
        with patch('vital_monitor.tahoma_active',return_value=True),patch('vital_monitor.vital_candidate',return_value=None),patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.count') as counts,patch('vital_monitor.provisional_hp_pair',wraps=provisional_hp_pair) as witness:
            self.assertEqual(self.tick(10),'~250/663 - ~37%')
            self.assertEqual(m.scheduler_report()['latest_provisional_sources'],{'hp':'observed_hp'})
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'provisional')
            self.assertEqual(m.scheduler_counts['hp']['unresolved_frames'],1)
            self.assertEqual(m.scheduler_counts['hp']['ocr_started'],1)
            self.assertFalse(m.cache['hp']);self.assertIsNone(m.native['hp'])
            worker.assert_called_once();witness.assert_called_once()
            self.assertEqual(self.tick(10.25),'~250/663 - ~37%')
            witness.assert_called_once()
            stamp,_,fraction,signature=m.latest['hp']
            m.numbers.put((self.key,stamp,'hp',signature,fraction,(251,663)))
            self.assertEqual(m.tick(self.app,self.config,1,10.3)['hp'][1],'251/663 - 38%')
            self.assertEqual(m.scheduler_report()['latest_display_sources']['hp'],'ocr_cache')
            counts.assert_any_call('vitals_observed_hp_provisional')
            counts.assert_any_call('vitals_observed_hp_disagree')
            self.assertNotIn(('vitals_disagree',),[c.args for c in counts.call_args_list])
            self.assertEqual(m.tick(self.app,self.config,1,12)['hp'][1],'— - —')

    def test_disabled_mode_and_fill_mismatch_never_show_witness(self):
        with patch('vital_monitor.tahoma_active',return_value=False),patch('vital_monitor.threading.Thread'),patch('vital_monitor.provisional_hp_pair') as witness:
            self.assertEqual(self.tick(10),'— - ~37%');witness.assert_not_called()
        self.m.clear_evidence();self.m.ocr_busy.clear()
        with patch('vital_monitor.tahoma_active',return_value=True),patch('vital_monitor.vital_candidate',return_value=None),patch('vital_monitor.threading.Thread'),patch('vital_monitor.bar_fraction',return_value=.8):
            self.assertEqual(self.tick(11),'— - ~80%')
            self.assertFalse(self.m.provisional_sources)

    def test_generated_and_native_priority_remain_unchanged(self):
        with patch('vital_monitor.tahoma_active',return_value=True),patch('vital_monitor.vital_candidate',return_value=(249,663)),patch('vital_monitor.threading.Thread'),patch('vital_monitor.provisional_hp_pair') as witness:
            self.assertEqual(self.tick(10),'~249/663 - ~37%')
            self.assertEqual(self.m.provisional_sources,{'hp':'generated'})
            witness.assert_not_called()
        self.m.clear_evidence();self.m.ocr_busy.clear()
        with patch('vital_monitor.tahoma_active',return_value=True),patch('vital_monitor.recognise_vital_pair',return_value=(250,663)),patch('vital_monitor.threading.Thread'),patch('vital_monitor.provisional_hp_pair') as witness:
            self.assertEqual(self.tick(11),'250/663 - 38%');witness.assert_not_called()
            self.assertFalse(self.m.provisional_sources)

    def test_hp_candidate_requires_production_fill_and_hp_scope(self):
        lo,hi=hp();read={140:lo,175:hi}.__getitem__
        self.assertEqual(provisional_hp_pair('hp',read,58/155),(250,663))
        for kind,fraction in (('mp',58/155),('hp',None),('hp',.8),('hp',float('nan'))):
            self.assertIsNone(provisional_hp_pair(kind,read,fraction))
        hi[3,79]=False
        self.assertIsNone(provisional_hp_pair('hp',read,58/155))

if __name__=='__main__':unittest.main()
