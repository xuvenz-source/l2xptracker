import unittest
from datetime import datetime,timedelta
from types import SimpleNamespace
from native_target_reward_audit import ReceiptClock,correlate_native,completed_audit

WALL=datetime(2026,12,11,12)
ANCHOR=(10.,WALL)

def reward(t,xp=10,sp=1,actor='You'):
    return ((WALL+timedelta(seconds=t)).isoformat(timespec='microseconds'),'xp',actor,'',xp,sp,'')

def track(*intervals,saturated=False):
    return dict(saturated=saturated,changes=[dict(start=a,end=b,before=10,after=0,change='red_to_empty')
                                             for a,b in intervals])

class NativeRewardAuditTests(unittest.TestCase):
    def audit(self,events,intervals=((0.,.5),),**kwargs):
        return correlate_native(track(*intervals,**kwargs),10.,ANCHOR,events)

    def test_unique_and_missing_are_only_subset_evidence(self):
        self.assertEqual(self.audit([reward(.8)])['counts'],{'unique_in_retained_subset':1})
        self.assertEqual(self.audit([reward(.8,actor='Party')])['counts'],{'no_observed_reward':1})

    def test_competitors_and_boundary_uncertainty(self):
        self.assertEqual(self.audit([reward(.8),reward(.8)])['counts'],{'competing_rewards':1})
        self.assertEqual(self.audit([reward(.8)],((0.,.5),(.6,1.)))['counts'],
                         {'competing_transitions':2})
        self.assertEqual(self.audit([reward(.1)])['counts'],{'clock_boundary_uncertain':1})

    def test_untimed_invalid_and_saturated(self):
        bad=('invalid','xp','You','',1,1,'')
        self.assertEqual(self.audit([bad,reward(.8)])['counts'],{'untimed_competitor':1})
        self.assertEqual(self.audit([reward(.8,xp=-1)])['counts'],{'invalid_reward':1})
        self.assertEqual(self.audit([reward(.8)],saturated=True)['status'],'transition_trace_saturated')
        self.assertEqual(correlate_native(track((0.,.5)),10.,None,[])['status'],'clock_unavailable')

    def test_streaming_audit_preserves_overlap_and_competing_counts(self):
        events=(reward(t) for t in (.8,3.1,10.,20.))
        r=self.audit(events,((0.,.5),(.6,1.),(9.5,10.)))
        self.assertEqual(r['counts'],{'competing_transitions':1,'competing_rewards':1,
                                     'unique_in_retained_subset':1})
        self.assertEqual(r['personal_xp_events'],4)

    def test_large_stream_and_empty_windows(self):
        r=self.audit((reward(100.+i) for i in range(10000)),())
        self.assertEqual(r['counts'],{})
        self.assertEqual(r['personal_xp_events'],10000)
        self.assertEqual(r['transitions'],0)

    def test_clock_shift_latches_and_no_absolute_times_exported(self):
        now=[10.];wall=[WALL]
        c=ReceiptClock(lambda:now[0],lambda:wall[0]);c.check()
        now[0]+=1;wall[0]+=timedelta(seconds=1);c.check()
        self.assertEqual(c.snapshot(),ANCHOR)
        wall[0]+=timedelta(seconds=1);c.check()
        self.assertIsNone(c.snapshot())
        now[0]+=1;c.check();self.assertIsNone(c.snapshot())
        self.assertNotIn('2026',str(self.audit([reward(.8)])))

    def test_session_binding_and_finalisation(self):
        plan=SimpleNamespace(session_id='a',completed_target_track=dict(track=track((0.,.5)),origin=10.,anchor=ANCHOR))
        a=SimpleNamespace(native_region_plan=plan,session_id='a',events=[reward(.8)],running=False,pending=1)
        self.assertIsNone(completed_audit(a))
        a.pending=0
        self.assertEqual(completed_audit(a)['counts'],{'unique_in_retained_subset':1})
        a.session_id='b';self.assertIsNone(completed_audit(a))


if __name__=='__main__':unittest.main()
