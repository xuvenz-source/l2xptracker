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

    def frame(self,seq,now,missing=(),pixel=1):
        self.now=now
        crops={k:np.full((15,20,3),pixel,np.uint8) for k in self.regions if k not in missing}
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

    def test_progress_abstention_breaks_confirmation_continuity(self):
        first=self.frame(1,0.)['progress']
        self.readers['progress'].return_value=(42,None)
        self.assertNotIn('progress',self.frame(2,1.))
        self.readers['progress'].return_value=(42,Decimal('12.34'))
        second=self.frame(3,2.)['progress']
        self.assertTrue(second.delivery.baseline)
        self.assertGreater(second.delivery.continuity,first.delivery.continuity)

    def test_exact_pairs_require_same_frame_fill_agreement(self):
        self.readers['vitals'].return_value=((.7,(70,100)),(.5,(9,100)))
        result=self.frame(1,0.)['vitals']
        self.assertEqual(result.values,(.7,.5))
        self.assertEqual(result.pairs,((70,100),None))
        counts=self.a.report()['counts']['vitals']
        self.assertEqual((counts['hp_exact'],counts['mp_fill_only']),(1,1))
        self.assertNotIn('70, 100',str(self.a.report()))

    def test_invalid_pair_preserves_fill_and_never_divides_by_zero(self):
        for pair in ((1,0),(-1,100),(101,100),(True,100),[50,100],(50.,100)):
            with self.subTest(pair=pair):
                self.setUp()
                self.readers['vitals'].return_value=((.5,pair),(None,(0,100)))
                result=self.frame(1,0.)['vitals']
                self.assertEqual(result.values,(.5,None))
                self.assertEqual(result.pairs,(None,None))

    def test_calibrated_vitals_use_exact_padded_numeric_crop(self):
        target=Target(7,42,'Game',800,600,'Class')
        frame=dict(left=0,top=0,width=160,height=80)
        bars={'hp':dict(left=4,top=20,width=120,height=10),
              'mp':dict(left=4,top=35,width=120,height=10)}
        status=dict(binding=['Game','Class',800,600],vitals=dict(frame=frame,bars=bars))
        reader=candidate_readers(target,{'player':frame},status,{})['vitals']
        rgb=np.zeros((80,160,3),np.uint8)
        rgb[19:31,14:114]=7
        with patch('native_region_candidates.bar_fraction',side_effect=[.7,.5]),patch(
                'native_region_candidates.recognise_vital_pair',side_effect=[(70,100),RuntimeError()]) as native:
            self.assertEqual(reader({'player':rgb}),((.7,(70,100)),(.5,None)))
        self.assertEqual(native.call_args_list[0].args[0].shape,(12,100,3))
        self.assertTrue((native.call_args_list[0].args[0]==7).all())
        self.assertEqual(native.call_args_list[0].args[1],.7)

    def test_target_track_is_scalar_and_requires_name(self):
        self.readers['target'].return_value=('target','Wolf',98)
        result=self.frame(1,0.)['target']
        self.assertEqual(result.values,('target','Wolf'))
        self.assertEqual(result.target_columns,98)
        self.readers['target'].return_value=('target',None,0)
        self.assertIsNone(self.frame(2,.3)['target'].target_columns)

    def test_idle_poll_uses_one_shared_policy_snapshot(self):
        self.policy=Mock(side_effect=self.policy)
        self.frame(1,0.)
        self.assertEqual(self.policy.call_count,7)
        self.policy.reset_mock()
        result=self.frame(2,.05)
        self.assertEqual(set(result),{'vitals','progress','target'})
        self.assertEqual(self.policy.call_count,1)
        self.assertEqual(self.a.report()['policy']['snapshot_candidates'],6)

    def test_empty_snapshot_skips_policy_and_failed_snapshot_is_permanent(self):
        self.policy=Mock(side_effect=self.policy)
        self.assertEqual(self.a.snapshot(self.policy),{})
        self.policy.assert_not_called()
        self.frame(1,0.)
        self.policy.side_effect=RuntimeError('unavailable')
        self.assertEqual(self.a.snapshot(self.policy),{})
        self.policy.side_effect=None
        self.policy.return_value=(0,self.contexts,True)
        self.assertEqual(self.a.snapshot(self.policy),{})
        self.assertEqual(self.a.report()['policy']['errors'],1)

    def test_shared_snapshot_invalidates_only_changed_context(self):
        self.frame(1,0.)
        self.contexts['target']='focused'
        result=self.a.snapshot(self.policy)
        self.assertEqual(set(result),{'vitals','progress'})
        self.contexts['target']=CTX
        self.assertNotIn('target',self.a.snapshot(self.policy))

    def enable_vital_cache(self):
        self.readers['vitals'].return_value=((.7,(70,100)),(.5,(50,100)))
        self.a=NativeRegionCandidates(self.regions,self.readers,clock=lambda:self.now,cache_vitals=True)

    def test_identical_success_reuses_decoder_but_not_delivery_metadata(self):
        self.enable_vital_cache()
        first=self.frame(1,0.)['vitals']
        second=self.frame(2,.2)['vitals']
        self.assertEqual(first.pairs,second.pairs)
        self.assertNotEqual(first.delivery.token,second.delivery.token)
        self.assertEqual(second.delivery.received_at,.2)
        self.readers['vitals'].assert_called_once()
        self.frame(3,.4,pixel=2)
        self.assertEqual(self.readers['vitals'].call_count,2)
        report=self.a.report()
        self.assertEqual(report['counts']['vitals']['exact_input_reused'],1)
        self.assertEqual(report['counts']['vitals']['decoder_calls'],2)
        self.assertEqual(report['vital_cache']['retained_bytes'],900)

    def test_partial_or_failed_decode_never_cached(self):
        self.enable_vital_cache()
        self.readers['vitals'].return_value=((.7,(70,100)),(.5,None))
        self.frame(1,0.);self.frame(2,.2)
        self.assertEqual(self.readers['vitals'].call_count,2)
        self.assertEqual(self.a.report()['vital_cache']['retained_bytes'],0)
        self.readers['vitals'].side_effect=RuntimeError()
        self.frame(3,.4)
        self.assertEqual(self.a.report()['vital_cache']['retained_bytes'],0)

    def test_context_gap_and_interrupt_clear_cache(self):
        self.enable_vital_cache()
        self.frame(1,0.)
        self.frame(2,.1,missing=('player',))
        self.assertEqual(self.a.report()['vital_cache']['retained_bytes'],0)
        self.frame(3,.2)
        self.contexts['player']='focused'
        self.frame(4,.4)
        self.assertEqual(self.readers['vitals'].call_count,3)
        self.a.interrupt()
        self.assertEqual(self.a.report()['vital_cache']['retained_bytes'],0)

    def test_oversized_input_does_not_retain_pixels(self):
        self.enable_vital_cache()
        with patch('native_region_candidates.VITAL_CACHE_MAX_BYTES',100):
            self.frame(1,0.);self.frame(2,.2)
        self.assertEqual(self.readers['vitals'].call_count,2)
        self.assertEqual(self.a.report()['vital_cache']['retained_bytes'],0)

    def test_other_groups_continue_independent_decoding(self):
        self.enable_vital_cache()
        self.frame(1,0.);self.frame(2,.3)
        self.frame(3,.6);self.frame(4,1.)
        self.assertEqual(self.readers['vitals'].call_count,1)
        self.assertEqual(self.readers['target'].call_count,4)
        self.assertEqual(self.readers['progress'].call_count,2)

    def test_chat_budget_defers_remaining_groups_and_breaks_continuity(self):
        first=self.frame(1,0.)
        self.now=1.
        crops={k:np.ones((15,20,3),np.uint8) for k in self.regions}
        for rgb in crops.values():rgb.setflags(write=False)
        batch=RegionFrame(2,1.,2,crops,0,frozenset())
        self.readers['vitals'].side_effect=lambda _: (.7,.5)
        budget=Mock(side_effect=[None,None,'budget','budget'])
        result=self.a.advance(CapturePoll('frame',1,batch),0,self.contexts,self.policy,
                              should_yield=budget)
        self.assertEqual(set(result),{'vitals'})
        self.assertEqual(self.readers['target'].call_count,1)
        self.assertEqual(self.a.report()['counts']['target']['deferred_for_chat'],1)
        fresh=self.frame(3,2.)['target']
        self.assertTrue(fresh.delivery.baseline)
        self.assertGreater(fresh.delivery.continuity,first['target'].delivery.continuity)

    def test_deferred_reader_gets_first_opportunity_on_next_due_poll(self):
        order=[]
        for name,reader in self.readers.items():
            value=reader.return_value
            reader.side_effect=lambda _,n=name,v=value:(order.append(n),v)[1]
        def poll(seq,now):
            self.now=now
            crops={k:np.ones((15,20,3),np.uint8) for k in self.regions}
            for rgb in crops.values():rgb.setflags(write=False)
            batch=RegionFrame(seq,now,seq,crops,0,frozenset())
            budget=Mock(side_effect=[None,None,'budget','budget'])
            return self.a.advance(CapturePoll('frame',1,batch),0,self.contexts,self.policy,
                                  should_yield=budget)
        self.assertEqual(set(poll(1,0.)),{'vitals'})
        self.assertEqual(set(poll(2,1.)),{'progress'})
        self.assertEqual(set(poll(3,2.)),{'target'})
        self.assertEqual(order,['vitals','progress','target'])
        self.assertEqual(self.a.report()['counts']['target']['deferred_priority_attempts'],1)
        self.assertEqual(self.a.report()['deferred_groups'],['vitals','progress'])

    def test_budget_exhaustion_during_context_check_prevents_reader_start(self):
        crops={k:np.ones((15,20,3),np.uint8) for k in self.regions}
        for rgb in crops.values():rgb.setflags(write=False)
        batch=RegionFrame(1,0.,1,crops,0,frozenset())
        budget=Mock(side_effect=[None,'budget','budget','budget'])
        self.assertEqual(self.a.advance(CapturePoll('frame',1,batch),0,self.contexts,
                                       self.policy,should_yield=budget),{})
        for reader in self.readers.values():reader.assert_not_called()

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

    def test_opt_in_level_miss_evidence_is_separate_from_progress_authority(self):
        target=Target(7,42,'Game',800,600,'Class')
        status={'binding':['Game','Class',800,600],'regions':{'level':RECT,'percent':RECT}}
        readers=candidate_readers(target,self.regions,status,{},level_evidence=True)
        self.a=NativeRegionCandidates(self.regions,readers,clock=lambda:self.now)
        with patch('native_region_candidates.recognise_status',
                   side_effect=[None,Decimal('12.34'),Decimal('12.34')]) as decode:
            self.assertNotIn('progress',self.frame(1,0.))
            self.assertNotIn('progress',self.frame(2,1.))
        self.assertEqual(decode.call_count,3)
        report=self.a.report()
        self.assertEqual(report['reader_diagnostics']['progress']['level_exact_miss_reused'],1)
        self.assertEqual(report['reader_diagnostics']['progress']['level_abstained'],2)
        self.assertEqual(len(report['level_miss_evidence']['progress']['samples']),1)
        self.assertNotIn('12.34',str(report))
        self.assertEqual(self.a.scheduler.report()['progress']['recognition_rejected'],2)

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
        self.assertEqual(dict(readers['progress'].diagnostic_counts),{'level_candidate':1,'percent_candidate':1})
        with patch('native_region_candidates.recognise_status',side_effect=[None,Decimal('12.34')]):
            self.assertEqual(readers['progress']({'level':np.ones((15,20,3),np.uint8),'percent':np.ones((15,20,3),np.uint8)}),(None,Decimal('12.34')))
        self.assertEqual(readers['progress'].diagnostic_counts['level_abstained'],1)
        self.assertEqual(candidate_readers(target,{'level':RECT},status,{}),{})


if __name__=='__main__':unittest.main()
