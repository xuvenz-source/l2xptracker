import unittest
import numpy as np
from capture_lifecycle import CapturePoll
from native_region_scheduler import NativeRegionScheduler
from window_capture import RegionFrame

RECT=dict(left=0,top=0,width=2,height=2)
CTX='background_obstructed'


class NativeRegionSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.regions={k:RECT for k in ('chat','player','level','percent','target')}
        self.contexts={k:CTX for k in self.regions}
        self.s=NativeRegionScheduler(self.regions)

    def frame(self,seq,now,*,epoch=1,generation=0,missing=(),epochs=None,revision=0,contexts=None):
        crops={k:np.ones((2,2,3),np.uint8) for k in self.regions if k not in missing}
        for v in crops.values():v.setflags(write=False)
        b=RegionFrame(seq,now,seq,crops,generation,frozenset(missing),epochs or {})
        return self.s.advance(CapturePoll('frame',epoch,b),revision,
            self.contexts if contexts is None else contexts,now)

    def test_coherent_progress_and_independent_cadence(self):
        a=self.frame(1,0.)
        self.assertEqual(set(a),{'vitals','progress','target'})
        p=a['progress']
        self.assertEqual(set(p.crops),{'level','percent'})
        self.assertTrue(p.baseline)
        self.assertFalse(p.crops['level'].flags.writeable)
        with self.assertRaises(TypeError):p.crops['level']=None
        self.assertEqual(set(self.frame(2,.2)),{'vitals'})
        b=self.frame(3,.3)
        self.assertEqual(set(b),{'target'})
        self.assertFalse(b['target'].baseline)

    def test_optional_target_gap_invalidates_only_target(self):
        a=self.frame(1,0.)
        self.frame(2,.1,missing=('target',),epochs={'target':1})
        self.assertFalse(self.s.accepts(a['target'],.1,0,self.contexts))
        self.assertTrue(self.s.accepts(a['progress'],.1,0,self.contexts))
        b=self.frame(3,.3,epochs={'target':2})
        self.assertTrue(b['target'].baseline)
        self.assertFalse(b['vitals'].baseline)

    def test_progress_requires_both_regions(self):
        a=self.frame(1,0.)
        self.frame(2,.1,missing=('percent',))
        self.assertFalse(self.s.accepts(a['progress'],.1,0,self.contexts))
        self.assertTrue(self.s.accepts(a['target'],.1,0,self.contexts))

    def test_epoch_revision_and_generation_invalidate_not_due_groups(self):
        for kwargs in ({'epoch':2},{'revision':1},{'generation':1}):
            with self.subTest(kwargs=kwargs):
                self.setUp()
                a=self.frame(1,0.)
                self.assertEqual(self.frame(2,.1,**kwargs),{})
                self.assertFalse(self.s.accepts(a['progress'],.1,kwargs.get('revision',0),self.contexts))
                b=self.frame(3,1.2,**kwargs)
                self.assertTrue(b['progress'].baseline)

    def test_context_change_on_empty_poll_invalidates(self):
        a=self.frame(1,0.)
        contexts=dict(self.contexts,target='focused')
        self.s.advance(CapturePoll('no_new_frame',1),0,contexts,.1)
        self.assertFalse(self.s.accepts(a['target'],.1,0,self.contexts))
        self.assertTrue(self.s.accepts(a['vitals'],.1,0,self.contexts))

    def test_result_expiration_and_new_dispatch(self):
        a=self.frame(1,0.)
        self.assertFalse(self.s.accepts(a['vitals'],.51,0,self.contexts))
        b=self.frame(2,.2)
        self.assertFalse(self.s.accepts(a['vitals'],.2,0,self.contexts))
        self.assertTrue(self.s.accepts(b['vitals'],.2,0,self.contexts))
        self.assertFalse(self.s.accepts(b['vitals'],.2,0,self.contexts,eligible=False))

    def test_stall_pause_and_duplicate_never_dispatch(self):
        a=self.frame(1,0.)
        self.assertEqual(self.frame(1,0.),{})
        self.s.advance(CapturePoll('no_new_frame',1),0,self.contexts,.6)
        self.assertFalse(self.s.accepts(a['progress'],.6,0,self.contexts))
        b=self.frame(2,1.1)
        self.assertTrue(b['progress'].baseline)
        self.s.advance(CapturePoll('paused',1),0,self.contexts,1.2)
        self.assertFalse(self.s.accepts(b['progress'],1.2,0,self.contexts))

    def test_no_partial_progress_group_with_unbound_level(self):
        s=NativeRegionScheduler({'player':RECT,'percent':RECT})
        self.assertEqual(set(s.groups),{'vitals'})

    def test_local_epoch_change_without_missing_poll_is_fenced(self):
        a=self.frame(1,0.)
        self.frame(2,.1,epochs={'target':2})
        self.assertFalse(self.s.accepts(a['target'],.1,0,self.contexts))
        self.assertTrue(self.frame(3,.3,epochs={'target':2})['target'].baseline)


if __name__=='__main__':unittest.main()
