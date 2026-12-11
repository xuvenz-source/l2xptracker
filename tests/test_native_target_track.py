import unittest
from unittest.mock import patch
from native_target_track import NativeTargetTrack
from native_target_continuity import NativeTargetContinuity
from native_region_candidates import RegionCandidate
from native_region_scheduler import RegionDelivery
from test_target_bar_witness import frame
from target_bar_audit import REGION

CTX='background_obstructed'


class NativeTargetTrackTests(unittest.TestCase):
    def test_witnessed_changes_and_unknown_break(self):
        t=NativeTargetTrack()
        for when,cols in ((1.,98),(1.25,40),(1.5,0),(1.75,150),(2.,None),(2.25,0)):
            t.observe(when,CTX,cols)
        r=t.report()
        self.assertEqual([x['change'] for x in r['changes']],
                         ['decrease','red_to_empty','empty_to_red'])
        self.assertEqual(r['counts']['red_to_empty'],1)
        self.assertEqual(r['counts']['unavailable'],1)

    def test_invalid_columns_context_and_gaps_never_bridge(self):
        for value in (True,-1,151,1.5,None):
            t=NativeTargetTrack();t.observe(1.,CTX,150)
            t.observe(1.1,CTX,value);t.observe(1.2,CTX,0)
            self.assertEqual(t.report()['changes'],[])
        t=NativeTargetTrack();t.observe(1.,CTX,150);t.observe(2.,CTX,0)
        t.observe(2.25,'focused',150)
        self.assertEqual(t.report()['changes'],[])

    def test_reward_snapshot_retains_only_depletion_windows(self):
        t=NativeTargetTrack()
        for when,cols in ((1.,150),(1.25,90),(1.5,0),(1.75,150)):
            t.observe(when,CTX,cols)
        snapshot=t.reward_snapshot()
        self.assertEqual([x['change'] for x in snapshot['changes']],['red_to_empty'])
        self.assertEqual(len(t.report()['changes']),3)
        snapshot['changes'][0]['before']=1
        self.assertEqual(t.reward_snapshot()['changes'][0]['before'],90)

    def test_bounded_retention_does_not_stop_counters(self):
        t=NativeTargetTrack(limit=1)
        for when,cols in ((1.,150),(1.25,0),(1.5,150),(1.75,0)):
            t.observe(when,CTX,cols)
        r=t.report()
        self.assertTrue(r['saturated'])
        self.assertEqual(len(r['changes']),1)
        self.assertEqual(r['counts']['red_to_empty'],2)
        self.assertEqual(r['counts']['unretained_changes'],2)

    def test_only_confirmed_distinct_same_name_observations_compare(self):
        t=NativeTargetContinuity()
        def sample(token,when,name,cols,continuity=0):
            d=RegionDelivery('target',token,1,0,token,0,when,(CTX,),None,False,continuity)
            return t.observe(RegionCandidate(d,('target',name),target_columns=cols),when)
        sample(1,1.,'Wolf',150)
        sample(2,1.25,'Wolf',0) # first confirmation, cannot use pre-confirmation bar
        sample(2,1.25,'Wolf',0)
        sample(3,1.5,'Wolf',150)
        sample(4,1.75,'Wolf',0)
        sample(5,2.,'Orc',150)
        sample(6,2.25,'Orc',0)
        sample(7,2.5,'Orc',150,1)
        sample(8,2.75,'Orc',0,1)
        r=t.report()['track']
        self.assertEqual([x['change'] for x in r['changes']],['empty_to_red','red_to_empty'])
        self.assertNotIn('Wolf',str(r))
        self.assertNotIn('Orc',str(r))

    def test_palette_witness_from_existing_fixture(self):
        from native_region_candidates import target_track_columns
        for columns in (0,98,150):
            self.assertEqual(target_track_columns(frame(columns),REGION),columns)
        rgb=frame(0);rgb[27:31,6:156]=0
        self.assertIsNone(target_track_columns(rgb,REGION))
        with patch('native_region_candidates.inspect_track',side_effect=RuntimeError()):
            self.assertIsNone(target_track_columns(rgb,REGION))


if __name__=='__main__':unittest.main()
