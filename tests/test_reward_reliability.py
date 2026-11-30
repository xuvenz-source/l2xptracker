"""Reported wording and conflict regressions; not new screenshot ground truth."""
import unittest
from collections import Counter
from unittest.mock import Mock,patch
import numpy as np
from tracker import parse,configured_ocr_rows,xp_numeric_candidate
from chat_style import CUSTOM_COLOURS
from review import ReviewQueue,review_fields
from vital_monitor import VitalMonitor
from vitals import vital_signature
from leveling import binding_for
from session_pause import PauseGate
from test_v06 import TARGET

def row(colour):
    a=np.zeros((17,350,3),np.uint8);a[4:13,8:310]=colour;return a

class RewardReliabilityTests(unittest.TestCase):
    def test_reported_adena_word_typo(self):
        first='You heave obtained 111 Adena.'
        second='You have obtained 111 Adena,'
        self.assertEqual(parse(first),('adena','You','Adena',111,0))
        with patch('tracker.single_ocr',side_effect=[first,second,'']):
            result=list(configured_ocr_rows([row((255,255,0))],CUSTOM_COLOURS))
        self.assertEqual(result[0][0],'line')
        self.assertEqual(parse(result[0][1]),('adena','You','Adena',111,0))
        for text in ('You heave obtained 1/1 Adena.','You heave obtained 2 Suede.','You heave acquired 10 XP and 1 SP.'):
            self.assertIsNone(parse(text))
    def test_different_adena_values_still_require_review(self):
        reads=['You heave obtained 126 Adena.','You have obtained 128 Adena,','']
        with patch('tracker.single_ocr',side_effect=reads),patch('tracker.strict_adena',return_value=None):
            result=list(configured_ocr_rows([row((255,255,0))],CUSTOM_COLOURS))
        self.assertEqual(result[0][0],'uncertain:adena')
        r=ReviewQueue().add('t',result[0][1],category='adena')
        fields=review_fields(r,parse,xp_numeric_candidate)
        self.assertEqual(fields['adena'],'')
        self.assertEqual(set(fields['options']),{'You have earned 126 Adena.','You have earned 128 Adena.'})
    def test_reported_xp_disagreement_stays_partial(self):
        reads=['YOU Haye acquired 321 XP and 12 SP.','YOU have acquired 221 AP and 12 SP,','You have acquired 721 XP and 12 SP.','You have acquired 321 XP and 12 SP.','You have acquired 321 XP and 12 SP.']
        with patch('tracker.single_ocr',side_effect=reads):
            result=list(configured_ocr_rows([row((255,0,255))],CUSTOM_COLOURS))
        self.assertEqual(result[0][0],'sp_partial')
        self.assertIn('12 SP; XP unknown',result[0][1])
    def test_stale_review_indices_rejected_without_mutation(self):
        for index,events in ((-1,[('t','xp','You','XP / SP',221,None,'partial')]),(1,[]),(0,[('other','xp','You','XP / SP',221,None,'partial')])):
            q=ReviewQueue();r=q.add('t','partial',index,221);before=list(events);totals=Counter({('You','XP / SP'):221})
            with self.assertRaisesRegex(ValueError,'no longer available'):
                q.approve(r.id,'You have acquired 221 XP and 9 SP.',parse,events,totals)
            self.assertEqual(events,before);self.assertIn(r.id,q.pending);self.assertEqual(totals['You','SP'],0)
    def test_quarantined_vital_signature_never_retried_or_displayed(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        m.key=(1,0,1,TARGET.hwnd,TARGET.pid);m.capture_busy=True
        bar=np.zeros((12,246,3),np.uint8);sig=vital_signature(bar)
        m.remember('hp',sig,(90,100));m.remember('hp',sig,(91,100))
        m.sample=(10,{'hp':.90,'mp':None});m.latest={'hp':(10,bar,.90,sig)}
        m.provisional={'hp':(90,100)}
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.tahoma_active',return_value=True):
            self.assertEqual(m.tick(a,config,1,10)['hp'],('HP','— - ~90%'))
            worker.assert_not_called()
            m.latest={'hp':(10,bar,.90,('changed',))}
            m.provisional={}
            m.tick(a,config,1,10.1)
            worker.assert_called_once()
