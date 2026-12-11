import unittest
from decimal import Decimal
from unittest.mock import Mock,patch
import numpy as np
from capture_lifecycle import CapturePoll
from native_region_candidates import NativeRegionCandidates,candidate_readers
from window_capture import RegionFrame
from window_focus import Target

RECT=dict(left=0,top=0,width=20,height=15)
CTX='background_obstructed'


class NativeCandidateTests(unittest.TestCase):
    def setUp(self):
        self.regions={k:RECT for k in ('player','level','percent','target')}
        self.contexts={k:CTX for k in self.regions}
        self.now=0.;self.revision=0;self.eligible=True
        self.readers={'vitals':Mock(return_value=(.7,.5)),
                      'progress':Mock(return_value=(42,Decimal('12.34'))),
                      'target':Mock(return_value=('target','Wolf'))}
        self.a=NativeRegionCandidates(self.regions,self.readers,clock=lambda:self.now)

    def policy(self):
        return self.revision,self.contexts,self.eligible

    def frame(self,seq,now,missing=()):
        self.now=now
        crops={k:np.ones((15,20,3),np.uint8) for k in self.regions if k not in missing}
        for rgb in crops.values():rgb.setflags(write=False)
        batch=RegionFrame(seq,now,seq,crops,0,frozenset(missing))
        return self.a.advance(CapturePoll('frame',1,batch),self.revision,self.contexts,
                              self.policy,eligible=self.eligible)

    def test_scalar_candidates_no_pixels_and_no_values_in_report(self):
        result=self.frame(1,0.)
        self.assertEqual(result['progress'].values,(42,Decimal('12.34')))
        self.assertEqual(result['target'].values,('target','Wolf'))
        self.assertTrue(all(c.delivery.crops is None for c in result.values()))
        self.assertNotIn('Wolf',str(self.a.report()))
        self.assertNotIn('12.34',str(self.a.report()))

    def test_invalid_candidates_abstain_and_partial_vitals_allowed(self):
        self.readers['progress'].return_value=(42,None)
        self.readers['target'].return_value=('unknown','Wolf')
        self.readers['vitals'].return_value=(float('nan'),.5)
        result=self.frame(1,0.)
        self.assertEqual(set(result),{'vitals'})
        self.assertEqual(result['vitals'].values,(None,.5))

    def test_reader_exception_is_local(self):
        self.readers['target'].side_effect=ValueError('private')
        result=self.frame(1,0.)
        self.assertEqual(set(result),{'vitals','progress'})
        self.assertEqual(self.a.report()['counts']['target']['errors'],1)

    def test_revision_race_rejects_candidates(self):
        def read(_):
            self.revision+=1
            return (.7,.5)
        self.readers['vitals'].side_effect=read
        self.assertEqual(self.frame(1,0.),{})
        self.readers['progress'].assert_not_called()

    def test_context_race_is_local(self):
        def read(_):
            self.contexts['target']='focused'
            return ('target','Wolf')
        self.readers['target'].side_effect=read
        result=self.frame(1,0.)
        self.assertEqual(set(result),{'vitals','progress'})

    def test_expired_and_withheld_candidates_never_revive(self):
        self.frame(1,0.)
        self.assertNotIn('target',self.frame(2,.1,('target',)))
        self.now=.6
        self.assertEqual(self.a.snapshot(self.policy),{})
        self.now=.2
        self.assertEqual(self.a.snapshot(self.policy),{})

    def test_pause_and_interrupt_clear_values(self):
        self.frame(1,0.);self.eligible=False
        self.assertEqual(self.a.snapshot(self.policy),{})
        self.eligible=True;self.a.interrupt()
        self.assertEqual(self.a.snapshot(self.policy),{})

    def test_calibrated_progress_requires_pair_and_matching_binding(self):
        target=Target(7,42,'Game',800,600,'Class')
        status={'binding':['Game','Class',800,600],'regions':{'level':RECT,'percent':RECT}}
        readers=candidate_readers(target,{'level':RECT,'percent':RECT},status,{})
        self.assertEqual(set(readers),{'progress'})
        with patch('native_region_candidates.recognise_status',
                   side_effect=[42,Decimal('12.34')]) as native:
            self.assertEqual(readers['progress']({'level':np.ones((15,20,3),np.uint8),
                'percent':np.ones((15,20,3),np.uint8)}),(42,Decimal('12.34')))
        self.assertEqual(native.call_count,2)
        self.assertEqual(candidate_readers(target,{'level':RECT},status,{}),{})


if __name__=='__main__':unittest.main()
