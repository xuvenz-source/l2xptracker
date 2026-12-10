"""Offline capture-to-attribution checks using original name and icon masks."""
import unittest
from unittest.mock import Mock,patch
import numpy as np
from target_native_lifecycle import NativeTargetLifecycle
from target_bar_audit import REGION
from target_frame_candidate import frame_candidate
from target_history import session_targets
from target_evidence import TargetEvidence
from test_target_frame_candidate import named_fixture
from window_focus import Target


def stamp(t):return f'2026-12-10T10:00:{t:06.3f}'


class NativeLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.evidence=TargetEvidence();self.owner=NativeTargetLifecycle(self.evidence)
        self.target=Target(1,2,'L2',800,600,'Game')
        self.cal=dict(schema=1,enabled=True,title='L2',window_class='Game',width=800,height=600,
                      frame=dict(left=20,top=20,width=160,height=45),name=dict(REGION))
        self.frame=named_fixture();self.policy=Mock(return_value=('run',1))
        self.guard=Mock(return_value=self.frame);self.clock=Mock()
        self.owner.begin('one')

    def sample(self,t,wall=None):
        self.clock.return_value=t
        with patch('target_lifecycle.guarded_target_capture',self.guard):
            return self.owner.sample(None,self.target,self.cal,{},None,self.policy,self.clock,lambda:stamp(t if wall is None else wall))

    def test_actual_native_capture_confirmations_and_no_thread(self):
        with patch('target_capture.threading.Thread') as thread:
            self.assertFalse(self.sample(1));self.assertTrue(self.sample(2));self.assertTrue(self.sample(3))
            thread.assert_not_called()
        self.assertEqual(self.owner.snapshot()['spans'],[dict(name='Kadif Werewolf',start='2026-12-10T10:00:02.000000',end='2026-12-10T10:00:03.000000')])
        self.assertEqual(self.owner.diagnostics()['native_candidates'],3)
        self.assertEqual(self.owner.diagnostics()['submitted'],0)
        self.assertEqual(len(self.evidence.snapshot()['samples']),3)
        self.assertFalse(self.owner.worker.busy)

    def test_missing_icons_interrupt_and_rewards_conserved(self):
        for t in (1,2,3,4):self.sample(t)
        self.frame[:,2:17]=0;self.assertFalse(self.sample(5))
        self.frame[:]=named_fixture()
        for t in (6,7,8,9):self.sample(t)
        data=self.owner.finish(10)
        self.assertEqual([(x['start'][17:19],x['end'][17:19]) for x in data['spans']],[('02','04'),('07','09')])
        events=[(stamp(2.5),'xp','You','XP / SP',100,5,''),
                (stamp(3),'adena','You','Adena',20,None,''),
                (stamp(5.5),'xp','You','XP / SP',200,10,''),
                (stamp(6),'item','You','Thread',2,None,''),
                (stamp(7.5),'xp','You','XP / SP',300,15,'')]
        decisions=[];rows=session_targets('one',dict(events=events,target_tracking=data),audit=decisions.append)['rows']
        by={r['target']:r for r in rows}
        self.assertEqual((by['Kadif Werewolf']['xp'],by[None]['xp']),(400,200))
        self.assertEqual(by['Kadif Werewolf']['adena'],20)
        self.assertEqual(by[None]['loot'],{'Thread':2})
        self.assertEqual(sum(r['xp'] for r in rows),600)
        self.assertEqual(sum(r['kills'] for r in rows),3)
        self.assertEqual([d['target'] for d in decisions],['Kadif Werewolf','Kadif Werewolf',None,None,'Kadif Werewolf'])

    def test_policy_change_during_reader_discards_candidate(self):
        self.sample(1)
        def reader(frame,region):
            result=frame_candidate(frame,region);self.policy.return_value=('run',2);return result
        self.owner._reader=reader
        self.assertFalse(self.sample(2));self.assertFalse(self.owner.snapshot()['spans'])
        self.assertIsNone(self.owner.worker.timeline.pending)
        self.assertEqual(self.owner.diagnostics()['native_stale'],1)
        self.owner._reader=frame_candidate
        self.assertFalse(self.sample(3));self.assertTrue(self.sample(4))

    def test_expired_result_and_metadata_failure_are_isolated(self):
        self.sample(1)
        def reader(frame,region):
            self.clock.return_value=5;return frame_candidate(frame,region)
        self.owner._reader=reader
        self.assertFalse(self.sample(2));self.assertIsNone(self.owner.worker.timeline.pending)
        self.owner._reader=Mock(side_effect=RuntimeError('native failure'))
        self.assertFalse(self.sample(3));self.assertEqual(self.owner.diagnostics()['native_errors'],1)
        self.assertFalse(self.owner.snapshot()['spans'])

    def test_monotonic_discontinuity_even_when_wall_time_is_contiguous(self):
        self.sample(1);self.assertTrue(self.sample(2))
        self.assertFalse(self.sample(5,wall=3));self.assertTrue(self.sample(6,wall=4))
        self.assertFalse(self.sample(6,wall=5))
        self.assertEqual(self.owner.diagnostics()['native_clock_breaks'],2)
        self.assertEqual(len(self.owner.snapshot()['spans']),2)
        self.assertTrue(all(s['start']==s['end'] for s in self.owner.snapshot()['spans']))

    def test_session_rollover_and_evidence_failure(self):
        self.sample(1);self.assertTrue(self.sample(2));saved=self.owner.finish(2.1)
        self.owner.begin('two');self.assertIsNone(self.owner.snapshot())
        self.assertFalse(self.evidence.snapshot()['samples'])
        with patch.object(self.evidence,'record',side_effect=RuntimeError('export')):
            self.assertFalse(self.sample(3));self.assertTrue(self.sample(4))
        self.assertEqual(self.owner.diagnostics()['evidence_errors'],2)
        self.assertEqual(saved['spans'][0]['start'],'2026-12-10T10:00:02.000000')
        self.assertEqual(self.owner.snapshot()['spans'][0]['start'],'2026-12-10T10:00:04.000000')

if __name__=='__main__':unittest.main()
