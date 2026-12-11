import unittest
from unittest.mock import Mock
import numpy as np
from window_capture import RegionFrame
from native_region_preview import NativeRegionPreview,readers_for
from window_focus import Target

CTX='background_obstructed'
RECT=dict(left=0,top=0,width=20,height=15)


class NativeRegionPreviewTests(unittest.TestCase):
    def setUp(self):
        self.now=0.
        self.reader=Mock(return_value='name_candidate')
        self.preview=NativeRegionPreview({'target':RECT},{'target':self.reader},
                                         clock=lambda:self.now,limit=2)
        self.rgb=np.ones((15,20,3),np.uint8)

    def sample(self,seq=1,received=None,missing=False):
        return RegionFrame(seq,self.now if received is None else received,seq,
            {} if missing else {'target':self.rgb},0,
            frozenset(('target',)) if missing else frozenset())

    def observe(self,batch,context=CTX,recheck=None):
        self.preview.observe('target',batch,context,recheck or (lambda:context))

    def test_bounded_cadence_and_no_values(self):
        self.observe(self.sample())
        self.now=.2;self.observe(self.sample(2))
        self.now=1.1;self.observe(self.sample(3))
        self.now=2.2;self.observe(self.sample(4))
        self.assertEqual(self.reader.call_count,2)
        self.assertEqual(self.preview.report()['counts']['target'],
                         {'attempts':2,CTX+'_name_candidate':2})

    def test_unavailable_and_expired_do_not_read(self):
        self.observe(self.sample(missing=True))
        self.observe(self.sample(2,received=-1.))
        self.reader.assert_not_called()
        self.assertEqual(self.preview.report()['counts']['target'],
                         {'unavailable':1,'rejected':1})

    def test_context_and_age_rechecked_after_read(self):
        self.observe(self.sample(),recheck=lambda:'focused')
        self.now=1.1
        def read(_):
            self.now+=.6
            return 'name_candidate'
        self.reader.side_effect=read
        self.observe(self.sample(2))
        self.assertEqual(self.preview.report()['counts']['target'],
                         {'attempts':2,'discarded':2})

    def test_source_reset_keeps_budget(self):
        self.observe(self.sample())
        self.preview.reset_source()
        self.now=1.1;self.observe(self.sample())
        self.preview.reset_source()
        self.now=2.2;self.observe(self.sample())
        self.assertEqual(self.reader.call_count,2)

    def test_unexpected_outcome_cannot_leak_reading(self):
        self.reader.return_value='private player name'
        self.observe(self.sample())
        self.assertEqual(self.preview.report()['counts']['target'],{'attempts':1,'errors':1})

    def test_calibration_must_match_selected_region_and_binding(self):
        target=Target(7,42,'Game',800,600,'Class')
        status=dict(binding=['Game','Class',800,600],regions={'level':RECT})
        self.assertEqual(set(readers_for(target,{'level':RECT},status,{})),{'level'})
        self.assertEqual(readers_for(target,{'level':dict(RECT,left=1)},status,{}),{})
        status['binding'][2]=801
        self.assertEqual(readers_for(target,{'level':RECT},status,{}),{})


if __name__=='__main__':unittest.main()
