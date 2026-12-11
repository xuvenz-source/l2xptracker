import threading
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from leveling import Progress,binding_for
from native_region_candidates import RegionCandidate
from native_region_scheduler import RegionDelivery
from native_region_session import NativeRegionPlan
from native_progress import NativeProgressFeed,native_progress_policy
from session_pause import PauseGate
from window_focus import Target

CTX='background_obstructed'
RECT=dict(left=0,top=0,width=20,height=15)


class NativeProgressTests(unittest.TestCase):
    def setUp(self):
        self.target=Target(7,42,'Game',800,600,'Class')
        self.plan=NativeRegionPlan({'chat':RECT,'level':RECT,'percent':RECT},
                                   {'progress':Mock()},target=self.target)
        self.app=SimpleNamespace(session_native_chat=True,native_region_plan=self.plan,
            target=self.target,running=True,selecting=False,run_id=1,api=Mock(),
            halt=threading.Event(),pause_gate=PauseGate())
        self.config=dict(mode='auto',cap=60,binding=binding_for(self.target),
                         regions={'level':RECT,'percent':RECT})
        self.context=Mock(return_value=CTX)
        self.feed=NativeProgressFeed();self.progress=Progress()

    def publish(self,token,when,level=42,pct='12.34',continuity=1,baseline=False):
        d=RegionDelivery('progress',token,1,0,token,0,when,(CTX,CTX),None,
                         baseline,continuity)
        self.plan.mailbox.publish({'progress':RegionCandidate(d,(level,Decimal(pct)))})

    def consume(self,now):
        policy=native_progress_policy(self.app,self.config,context=self.context)
        return self.feed.consume(self.app,self.config,self.progress,now,policy,context=self.context)

    def test_same_delivery_cannot_confirm_initial_reading(self):
        self.publish(1,1.,baseline=True)
        self.assertEqual(self.consume(1.1),(42,Decimal('12.34'),False))
        self.assertIsNone(self.consume(1.2))
        self.assertIsNone(self.progress.level)
        self.publish(2,2.)
        self.assertEqual(self.consume(2.1),(42,Decimal('12.34'),True))
        self.assertEqual(self.progress.seen,2.)

    def test_continuity_change_clears_pending_even_if_baseline_not_seen(self):
        self.publish(1,1.);self.consume(1.1)
        self.publish(2,2.,continuity=2)
        self.assertFalse(self.consume(2.1)[2])
        self.publish(3,3.,continuity=2)
        self.assertTrue(self.consume(3.1)[2])

    def test_gap_cannot_confirm_unusual_reading(self):
        self.publish(1,1.);self.consume(1.1)
        self.publish(2,4.)
        self.assertFalse(self.consume(4.1)[2])

    def test_outside_cap_and_stale_never_update(self):
        self.publish(1,1.,level=61)
        self.assertIsNone(self.consume(1.1))
        self.publish(2,2.)
        self.assertIsNone(self.consume(2.6))
        self.assertIsNone(self.progress.level)

    def test_visible_manual_and_pause_use_desktop_policy(self):
        self.context.return_value='background_visible'
        self.assertIsNone(native_progress_policy(self.app,self.config,context=self.context))
        self.context.return_value=CTX
        self.config['mode']='manual'
        self.assertIsNone(native_progress_policy(self.app,self.config,context=self.context))
        self.config['mode']='auto';self.app.pause_gate.toggle()
        self.assertIsNone(native_progress_policy(self.app,self.config,context=self.context))

    def test_context_race_rejects_and_calibration_must_match(self):
        self.publish(1,1.)
        self.context.side_effect=[CTX,CTX,'focused','focused']
        self.assertIsNone(self.consume(1.1))
        self.context.side_effect=None
        self.config['regions']=dict(self.config['regions'],level=dict(RECT,left=1))
        self.assertIsNone(self.consume(1.1))

    def test_unusual_or_invalid_new_observation_marks_previous_value_unconfirmed(self):
        self.publish(1,1.);self.consume(1.1)
        self.publish(2,2.);self.consume(2.1)
        self.assertTrue(self.feed.confirmed)
        self.publish(3,3.,level=43);self.assertFalse(self.consume(3.1)[2])
        self.assertFalse(self.feed.confirmed)
        self.assertEqual(self.progress.level,42)
        self.publish(4,4.,level=61);self.consume(4.1)
        self.assertFalse(self.feed.confirmed)
        self.assertIsNone(self.progress.candidate)

    def test_reset_clears_unconfirmed_but_preserves_confirmed_value(self):
        self.publish(1,1.);self.consume(1.1)
        self.publish(2,2.);self.consume(2.1)
        self.publish(3,3.,level=43);self.consume(3.1)
        self.feed.reset(self.progress)
        self.assertEqual(self.progress.level,42)
        self.assertIsNone(self.progress.candidate)


if __name__=='__main__':unittest.main()
