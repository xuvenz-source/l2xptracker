import threading
import unittest
from decimal import Decimal
from queue import Queue
from unittest.mock import Mock,patch
import numpy as np
from capture_lifecycle import CapturePoll
from native_chat_session import NativeChatSession
from native_region_session import NativeRegionPlan,prepare_region_plan
from session_pause import PauseGate
from window_capture import RegionFrame
from window_focus import Target

CHAT=dict(left=0,top=0,width=20,height=60)
RECT=dict(left=30,top=0,width=20,height=15)
CTX='background_obstructed'


class NativeRegionSessionTests(unittest.TestCase):
    def setUp(self):
        self.now=1.;self.halt=threading.Event();self.gate=PauseGate()
        self.target=Target(7,42,'Game',800,600,'Class')
        self.reader=Mock(return_value=(42,Decimal('12.34')))
        self.plan=NativeRegionPlan({'chat':CHAT,'level':RECT,'percent':RECT},
                                   {'progress':self.reader})
        self.source=Mock();self.source.terminal=None
        self.shadow=Mock();self.shadow.last_observation='valid'
        self.shadow.observe.return_value=None
        self.context=Mock(return_value=CTX)
        self.session=NativeChatSession(Mock(),self.target,CHAT,15,{'item':'#00FF00'},
            self.halt,Queue(),self.gate,lifecycle=self.source,shadow=self.shadow,
            context=self.context,clock=lambda:self.now,region_plan=self.plan)

    def poll(self,seq,now,epoch=1,missing=()):
        self.now=now
        crops={k:np.ones((r['height'],r['width'],3),np.uint8)
               for k,r in self.plan.regions.items() if k not in missing}
        for rgb in crops.values():rgb.setflags(write=False)
        self.source.poll.return_value=CapturePoll('frame',epoch,
            RegionFrame(seq,now,seq,crops,0,frozenset(missing)))
        return self.session.step()

    def start(self):
        self.assertEqual(self.poll(1,1.),'source_baseline')
        self.assertEqual(self.poll(2,1.1),'no_rows')
        self.assertIn('progress',self.plan.mailbox.read(0,self.now))

    def test_backlog_yields_auxiliary_but_preserves_chat_polling(self):
        self.session.jobs=Queue(maxsize=8)
        for _ in range(4):self.session.jobs.put_nowait('existing')
        self.poll(1,1.);self.poll(2,1.1)
        self.reader.assert_not_called()
        self.assertEqual(self.source.poll.call_count,2)
        self.assertEqual(self.session.jobs.qsize(),4)
        self.assertEqual(self.plan.mailbox.read(0,self.now),{})
        self.session.jobs.get_nowait()
        self.poll(3,1.2)
        self.reader.assert_not_called() # hysteresis
        self.session.jobs.get_nowait()
        self.poll(4,1.3)
        self.reader.assert_called_once()
        self.assertEqual(self.session.report()['counts']['aux_yield_backlog'],3)

    def test_slow_chat_processing_yields_auxiliary(self):
        self.poll(1,1.)
        def slow(*args):
            self.now+=.05
            return None
        self.shadow.observe.side_effect=slow
        self.assertEqual(self.poll(2,1.1),'no_rows')
        self.reader.assert_not_called()
        self.assertEqual(self.session.report()['counts']['aux_yield_budget'],1)
        self.assertEqual(self.plan.mailbox.read(0,self.now),{})

    def test_old_ui_time_or_revision_does_not_destroy_new_publication(self):
        self.start()
        self.assertEqual(self.plan.mailbox.read(0,1.05),{})
        self.assertEqual(self.plan.mailbox.read(1,1.1),{})
        self.assertIn('progress',self.plan.mailbox.read(0,1.2))
        self.assertEqual(self.plan.mailbox.read(0,1.7),{})
        self.assertEqual(self.plan.mailbox.read(0,1.2),{})

    def test_one_poll_per_step_and_scalar_handoff(self):
        self.start()
        self.assertEqual(self.source.poll.call_count,2)
        self.reader.assert_called_once()
        candidate=self.plan.mailbox.read(0,self.now)['progress']
        self.assertEqual(candidate.values,(42,Decimal('12.34')))
        self.assertIsNone(candidate.delivery.crops)
        self.assertNotIn('12.34',str(self.session.report()))

    def test_source_factory_keeps_auxiliary_regions_optional(self):
        with patch('native_chat_session.CaptureLifecycle') as factory:
            NativeChatSession(Mock(),self.target,CHAT,15,{'item':'#00FF00'},
                self.halt,Queue(),self.gate,region_plan=self.plan)
        factory.assert_called_once()
        self.assertEqual(factory.call_args.args[2],self.plan.regions)
        self.assertEqual(set(factory.call_args.kwargs['optional_regions']),{'level','percent'})

    def test_region_loss_does_not_stop_chat(self):
        self.start()
        self.assertEqual(self.poll(3,1.2,missing=('percent',)),'no_rows')
        self.assertEqual(self.plan.mailbox.read(0,self.now),{})
        self.assertIsNone(self.session.terminal)

    def test_pause_revision_and_close_clear_mailbox(self):
        self.start();self.gate.toggle()
        self.assertEqual(self.plan.mailbox.read(1,self.now),{})
        self.assertEqual(self.session.step(),'paused')
        self.session.close()
        self.assertTrue(self.plan.mailbox.closed)
        self.assertEqual(self.plan.mailbox.read(0,self.now),{})

    def test_auxiliary_finalisation_error_closes_mailbox_and_retires_source(self):
        self.start()
        self.session.auxiliary.adapter.interrupt=Mock(side_effect=RuntimeError())
        self.session.close()
        self.assertTrue(self.plan.mailbox.closed)
        self.assertTrue(self.session.auxiliary.failed)
        self.assertIsNone(self.plan.completed_target_track)
        self.source.close.assert_called_once()
        self.assertEqual(self.session.counts['aux_close_errors'],1)

    def test_auxiliary_reader_error_is_local(self):
        self.reader.side_effect=RuntimeError()
        self.assertEqual(self.poll(1,1.),'source_baseline')
        self.assertEqual(self.poll(2,1.1),'no_rows')
        self.assertEqual(self.session.report()['regions']['counts']['progress']['errors'],1)
        self.assertIsNone(self.session.terminal)

    def test_revision_race_during_auxiliary_recognition(self):
        def read(_):
            self.gate.toggle();self.gate.toggle()
            return (42,Decimal('12.34'))
        self.reader.side_effect=read
        self.poll(1,1.);self.poll(2,1.1)
        self.assertEqual(self.plan.mailbox.read(2,self.now),{})

    def test_target_continuity_uses_admitted_source_without_exporting_name(self):
        from native_region_session import NativeRegionSession
        plan=NativeRegionPlan({'chat':CHAT,'target':RECT},
                               {'target':Mock(return_value=('target','Wolf'))})
        self.plan=plan
        self.session.auxiliary=NativeRegionSession(plan,Mock(),self.target,CHAT,
            self.halt,self.gate,clock=lambda:self.now,context=self.context)
        self.poll(1,1.);self.poll(2,1.1);self.poll(3,1.4)
        report=self.session.report()['regions']['target_continuity']
        self.assertEqual(report['counts']['confirmed_intervals'],1)
        self.assertNotIn('Wolf',str(report))
        self.poll(4,1.5,missing=('target',))
        self.poll(5,1.8)
        report=self.session.report()['regions']['target_continuity']
        self.assertEqual(report['counts']['confirmed_intervals'],1)
        self.assertEqual(report['confirmed_seconds'],0.)
        self.session.close()
        self.assertEqual(plan.completed_target_intervals['intervals'][0]['name'],'Wolf')
        self.assertNotIn('Wolf',str(self.session.report()))
        self.assertTrue(plan.mailbox.closed)

    def test_plan_requires_coherent_calibration(self):
        status=dict(binding=['Game','Class',800,600],regions={'level':RECT})
        self.assertIsNone(prepare_region_plan(self.target,CHAT,status,{}))
        status['regions']['percent']=RECT
        plan=prepare_region_plan(self.target,CHAT,status,{})
        self.assertEqual(set(plan.readers),{'progress'})
        self.assertEqual(set(plan.regions),{'chat','level','percent'})


if __name__=='__main__':unittest.main()
