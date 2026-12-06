import unittest
from unittest.mock import Mock,patch
from bundle_06346_0833_replay import run_replay,mana_cases
from vital_digits import exact_native_pair,recognise_vital_gray
from vital_monitor import VitalMonitor,FILL_CONFLICT_RETRY_SECONDS
from leveling import binding_for
from session_pause import PauseGate
from test_v06 import TARGET
from test_vital_responsiveness import digits
from vitals import vital_signature


class First06346EvidenceTests(unittest.TestCase):
    def test_recorded_native_mana_pairs_preserve_fill_guard(self):
        for expected,fraction,count,gray in mana_cases():
            self.assertEqual(exact_native_pair(gray),expected)
            self.assertIsNone(recognise_vital_gray(gray,fraction))
            self.assertEqual(recognise_vital_gray(gray,expected[0]/expected[1]),expected)

    def test_reward_replay_never_accepts_wrong_reward_or_numeric_token(self):
        report=run_replay()
        self.assertEqual([r['row'] for r in report['rewards']],[1,2,3,7])
        self.assertEqual(sum(r['observations'] for r in report['mana']),12)
        for row in report['rewards']:
            for mode in ('strict','expanded'):
                r=row[mode]
                self.assertIn(r['candidate'],(None,row['expected']))
                for t in r['tokens']:
                    self.assertIn(t['candidate'],(None,t['expected']))
        self.assertEqual(run_replay(),report)

    def test_conflict_retry_preserves_first_attempt_and_retries_after_six_seconds(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        bar=digits();sig=vital_signature(bar);m.native_fill_conflicts['mp']=True
        def tick(now,signature=sig,fraction=.052):
            m.latest={'mp':(now,bar,fraction,signature)};m.sample=(now,{'mp':fraction})
            return m.tick(a,config,1,now)['mp'][1]
        with patch('vital_monitor.threading.Thread') as worker:
            tick(10);worker.assert_called_once()
            m.numbers.put((key,10,'mp',sig,.052,None))
            tick(11)
            self.assertEqual(tick(12),'— - ~5%')
            self.assertEqual(m.scheduler_gates['mp'],'native_fill_conflict_backoff')
            tick(11+FILL_CONFLICT_RETRY_SECONDS-.01)
            worker.assert_called_once()
            tick(11+FILL_CONFLICT_RETRY_SECONDS)
            self.assertEqual(worker.call_count,2)

    def test_changed_input_bypasses_extended_backoff(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        bar=digits();sig=vital_signature(bar)
        for new_signature,new_fraction in ((('changed',),.052),(sig,.07)):
            m.clear_evidence();m.record_failure('mp',(sig,.052),10)
            m.native_fill_conflicts['mp']=True
            m.latest={'mp':(11,bar,new_fraction,new_signature)};m.sample=(11,{'mp':new_fraction})
            with patch('vital_monitor.threading.Thread') as worker:
                m.tick(a,config,1,11)
                worker.assert_called_once()
            m.ocr_busy.clear()


    def test_repeated_exact_fill_conflicts_back_off_to_bounded_24_seconds(self):
        from vital_monitor import FILL_CONFLICT_MAX_RETRY_SECONDS
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        m.next_capture=1000
        bar=digits();sig=vital_signature(bar);m.native_fill_conflicts['mp']=True
        def tick(now,signature=sig,fraction=.052):
            m.latest={'mp':(now,bar,fraction,signature)};m.sample=(now,{'mp':fraction})
            return m.tick(a,config,1,now)['mp'][1]
        with patch('vital_monitor.threading.Thread') as worker:
            now=10.
            self.assertEqual(tick(now),'— - ~5%')
            worker.assert_called_once()
            for i,delay in enumerate((6.,12.,24.,24.,24.)):
                m.numbers.put((key,now,'mp',sig,.052,None))
                now+=1
                tick(now)
                self.assertEqual(worker.call_count,i+1)
                self.assertEqual(tick(now+delay-.01),'— - ~5%')
                self.assertEqual(m.scheduler_gates['mp'],'native_fill_conflict_backoff')
                self.assertEqual(worker.call_count,i+1)
                now+=delay
                tick(now)
                self.assertEqual(worker.call_count,i+2)
            self.assertEqual(FILL_CONFLICT_MAX_RETRY_SECONDS,24.)
            self.assertEqual(m.scheduler_report()['bars']['mp']['native_fill_conflict_backoff_ticks'],10)
            # A changed fill has no delay from the failed old identity.
            m.numbers.put((key,now,'mp',sig,.052,None))
            tick(now+1,fraction=.07)
            self.assertEqual(worker.call_count,7)
            self.assertIsNone(m.retry_state('mp',(sig,.07),now+1))
