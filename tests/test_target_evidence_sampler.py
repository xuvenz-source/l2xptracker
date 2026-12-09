import unittest,threading
from unittest.mock import Mock,patch
import numpy as np
from window_focus import Target
from session_pause import PauseGate
from target_evidence_sampler import TargetEvidenceSampler


class TargetEvidenceSamplerTests(unittest.TestCase):
    def setUp(self):
        self.target=Target(1,2,'L2',800,600,'Game')
        self.cal=dict(schema=1,enabled=True,title='L2',window_class='Game',
            width=800,height=600,frame=dict(left=10,top=10,width=100,height=30),
            name=dict(left=2,top=2,width=80,height=14))
        self.sampler=TargetEvidenceSampler(self.target,self.cal)
        self.gate=PauseGate()
        self.halt=threading.Event()
        self.frame=np.zeros((30,100,3),np.uint8)
        self.guard=Mock(return_value=self.frame)

    def poll(self,now,revision=None):
        if revision is None:revision=self.gate.snapshot()[1]
        with patch('target_evidence_sampler.guarded_target_capture',self.guard):
            return self.sampler.poll(None,self.target,{},None,self.gate,self.halt,now,revision,
                lambda:'2026-12-08T07:00:01')

    def test_sparse_collection_no_catchup_and_owned_snapshot(self):
        self.assertTrue(self.poll(1))
        self.assertFalse(self.poll(1.9))
        self.assertTrue(self.poll(3))
        self.assertTrue(self.poll(100))
        self.assertFalse(self.poll(100.1))
        self.assertEqual(self.guard.call_count,3)
        self.frame.fill(255)
        self.assertEqual(self.sampler.evidence.count(),3)
        self.assertEqual(self.sampler.evidence.snapshot()['samples'][0][1][0],0)

    def test_manual_pause_resume_and_stop(self):
        self.gate.toggle()
        self.assertFalse(self.poll(1))
        self.guard.assert_not_called()
        self.gate.toggle()
        self.assertFalse(self.poll(2)) # policy-rejected attempt is also rate limited
        self.assertTrue(self.poll(3))
        self.halt.set()
        self.assertFalse(self.poll(5))
        self.guard.assert_called_once()

    def test_revision_change_during_capture_discards_sample(self):
        def grab(*args):
            self.gate.toggle();self.gate.toggle()
            return self.frame
        self.guard.side_effect=grab
        self.assertFalse(self.poll(1))
        self.assertEqual(self.sampler.evidence.count(),0)

    def test_rebind_even_same_target_retires_until_next_session(self):
        self.gate.toggle()
        self.gate.replace_binding(self.target,dict(left=0,top=0,width=100,height=100))
        self.gate.toggle()
        self.assertFalse(self.poll(1))
        self.assertTrue(self.sampler.rebound)
        self.guard.assert_not_called()

    def test_failed_guard_does_not_affect_session(self):
        self.guard.side_effect=RuntimeError('capture')
        self.assertFalse(self.poll(1))
        self.guard.side_effect=None
        self.assertFalse(self.poll(2))
        self.assertTrue(self.poll(3))
        self.assertFalse(self.halt.is_set())
        self.assertEqual(self.sampler.evidence.count(),1)

    def test_disabled_or_mismatched_calibration_rejected(self):
        for c in (None,dict(self.cal,enabled=False),dict(self.cal,width=900)):
            with self.assertRaises(ValueError):TargetEvidenceSampler(self.target,c)

    def test_not_due_avoids_capture_gate_and_native_work(self):
        self.assertTrue(self.poll(1))
        with patch.object(self.gate,'accepts',side_effect=AssertionError('not due')):
            self.assertFalse(self.poll(1.5,0))
        self.guard.assert_called_once()
        self.assertEqual(self.sampler.evidence.summary(),dict(retained=1,raw_bytes=9000,dropped=0,unique_name_crops=1,duplicate_evictions=0,
            unique_frame_variants=1,frame_duplicate_evictions=0))

    def test_opt_in_sampler_prefers_distinct_frames_without_extra_capture(self):
        from target_evidence import MAX_SAMPLES
        self.frame[20,6:20]=[255,0,0]
        self.assertTrue(self.poll(1))
        self.frame[20,6:20]=0
        for i in range(MAX_SAMPLES+4):
            self.assertTrue(self.poll(3+i*2))
        report=self.sampler.diagnostics()
        self.assertEqual(report['unique_name_crops'],1)
        self.assertEqual(report['unique_frame_variants'],2)
        self.assertEqual(report['retained'],MAX_SAMPLES)
        self.assertEqual(report['frame_duplicate_evictions'],5)
        self.assertEqual(report['accepted'],self.guard.call_count)
        self.assertEqual(self.sampler.evidence.snapshot()['samples'][0][0]['id'],1)

    def test_diagnostics_distinguish_empty_capture_and_guard_rejection(self):
        self.guard.return_value=None
        self.assertFalse(self.poll(1))
        self.assertFalse(self.poll(1.5))
        self.guard.return_value=self.frame
        self.assertTrue(self.poll(3))
        self.guard.side_effect=RuntimeError('grab')
        self.assertFalse(self.poll(5))
        self.guard.side_effect=None
        self.gate.toggle()
        self.assertFalse(self.poll(7))
        report=self.sampler.diagnostics()
        self.assertEqual({k:report[k] for k in ('attempts','accepted','guard_rejected','policy_rejected','errors')},
            dict(attempts=4,accepted=1,guard_rejected=1,policy_rejected=1,errors=1))
        self.assertEqual(report['retained'],1)
        self.assertEqual(report['interval_seconds'],2.0)

    def test_rebinding_reports_retirement_once(self):
        self.gate.toggle()
        self.gate.replace_binding(self.target,dict(left=0,top=0,width=100,height=100))
        self.gate.toggle()
        self.assertFalse(self.poll(1))
        self.assertFalse(self.poll(10))
        report=self.sampler.diagnostics()
        self.assertTrue(report['retired'])
        self.assertEqual(report['rebound'],1)
        self.assertEqual(report['attempts'],1)
        self.guard.assert_not_called()

    def test_target_poll_timer_is_registered_and_visible_to_resource_recorder(self):
        from performance_stats import PerformanceStats
        from resource_monitor import ResourceMonitor
        stats=PerformanceStats();monitor=ResourceMonitor(True)
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None,gui=lambda:(None,None))
        stats.record('target_evidence_poll',.02,cpu=.01)
        monitor.poll(stats,{},wall=.5,cpu=.2,memory=lambda:None,gui=lambda:(None,None))
        operation=stats.operation('target_evidence_poll')
        self.assertEqual(operation['calls'],1)
        self.assertEqual(operation['total_thread_cpu_ms'],10)
        self.assertEqual(monitor.report()['peak']['top_operations'],
                         [dict(operation='target_evidence_poll',cpu_ms=10.,calls=1)])

    def test_setup_diagnostics_distinguish_opt_out_calibration_and_binding(self):
        from target_evidence_sampler import prepare_target_sampler,target_sampler_report
        for cal,requested,target,reason in (
                (None,False,self.target,'not_requested'),
                (None,True,self.target,'missing_calibration'),
                ({},True,self.target,'invalid_calibration'),
                (dict(self.cal,enabled=False),True,self.target,'calibration_disabled'),
                (dict(self.cal,width=900),True,self.target,'binding_mismatch'),
                (self.cal,True,None,'binding_unavailable')):
            sampler,state=prepare_target_sampler(target,cal,requested)
            self.assertIsNone(sampler)
            self.assertEqual(state,reason)
            self.assertEqual(target_sampler_report(sampler,state),dict(setup_state=reason,retained=0))
        sampler,state=prepare_target_sampler(self.target,self.cal,True)
        report=target_sampler_report(sampler,state)
        self.assertEqual(report['setup_state'],'configured')
        self.assertEqual(report['attempts'],0)
        self.assertEqual(report['retained'],0)
        self.assertNotIn('title',report)
        self.assertNotIn('name',report)

    def test_preparation_runs_outside_gate_and_publication_inside(self):
        evidence=self.sampler.evidence
        prepare=evidence._prepare;publish=evidence._publish
        def checked_prepare(*args):
            self.assertFalse(self.gate.lock.locked())
            return prepare(*args)
        def checked_publish(*args):
            self.assertTrue(self.gate.lock.locked())
            return publish(*args)
        with patch.object(evidence,'_prepare',side_effect=checked_prepare),patch.object(
                evidence,'_publish',side_effect=checked_publish):
            self.assertTrue(self.poll(1))
        self.assertEqual(evidence.count(),1)

    def test_pause_resume_during_hashing_discards_prepared_frame(self):
        evidence=self.sampler.evidence;prepare=evidence._prepare
        def change_policy(*args):
            result=prepare(*args)
            self.assertFalse(self.gate.lock.locked())
            self.gate.toggle();self.gate.toggle()
            return result
        with patch.object(evidence,'_prepare',side_effect=change_policy),patch.object(evidence,'_publish') as publish:
            self.assertFalse(self.poll(1))
            publish.assert_not_called()
        self.assertEqual(evidence.count(),0)
        self.assertEqual(self.sampler.diagnostics()['policy_rejected'],1)
        self.assertTrue(self.poll(3))
        self.assertEqual(evidence.snapshot()['samples'][0][0]['id'],1)

    def test_stop_during_preparation_and_invalid_prepared_sample(self):
        evidence=self.sampler.evidence;prepare=evidence._prepare
        def stop(*args):
            result=prepare(*args)
            self.halt.set()
            return result
        with patch.object(evidence,'_prepare',side_effect=stop),patch.object(evidence,'_publish') as publish:
            self.assertFalse(self.poll(1))
            publish.assert_not_called()
        self.halt.clear()
        self.guard.return_value=np.zeros((3,4,3),np.uint8)
        with patch.object(evidence,'_publish') as publish:
            self.assertFalse(self.poll(3))
            publish.assert_not_called()
        report=self.sampler.diagnostics()
        self.assertEqual(report['policy_rejected'],1)
        self.assertEqual(report['record_rejected'],1)
        self.assertEqual(report['retained'],0)

    def test_status_distinguishes_opt_out_and_next_session_choice(self):
        from target_evidence_sampler import target_status_text
        for reason,phrase in (('not_requested','not requested'),('missing_calibration','No saved'),
                ('invalid_calibration','invalid'),('binding_mismatch','does not match'),
                ('setup_error','setup failed'),(None,'No target evidence session')):
            text=target_status_text(None,reason,running=True,requested=True)
            self.assertIn(phrase,text)
            self.assertIn('Next session: target evidence enabled',text)
        self.assertIn('Next session: target evidence disabled',target_status_text(None,None))
        self.guard.assert_not_called()

    def test_status_reports_actual_retained_counts_without_reading_game(self):
        from target_evidence_sampler import target_status_text
        self.assertIn('Waiting for an eligible chat capture',target_status_text(self.sampler,'configured',running=True))
        self.guard.return_value=None
        self.assertFalse(self.poll(1))
        self.guard.return_value=self.frame
        self.assertTrue(self.poll(3))
        before=self.guard.call_count
        text=target_status_text(self.sampler,'configured',running=True)
        self.assertIn('1 retained target crops (1 accepted of 2 attempts)',text)
        self.assertIn('Capture guard rejected 1',text)
        self.assertIn('Previous session',target_status_text(self.sampler,'configured'))
        self.assertIn('disabled after an error',target_status_text(self.sampler,'poll_disabled_after_error',running=True))
        self.assertEqual(self.guard.call_count,before)

    def test_retired_status_preserves_retained_evidence(self):
        from target_evidence_sampler import target_status_text
        self.assertTrue(self.poll(1))
        self.gate.toggle()
        self.gate.replace_binding(self.target,dict(left=0,top=0,width=100,height=100))
        self.gate.toggle()
        self.assertFalse(self.poll(3))
        text=target_status_text(self.sampler,'configured',running=True)
        self.assertIn('retired after rebinding',text)
        self.assertIn('1 retained target crops',text)
        self.assertIn('Policy rejected 1',text)
