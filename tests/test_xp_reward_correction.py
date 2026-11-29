import unittest
from unittest.mock import patch
from review import ReviewQueue,correct_counted_xp
from history import totals_for,count_kills
from tracker import check_xp_pixel_conflict


class RewardCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.old=('2026-11-30T00:51:33.870979','xp','You','XP / SP',362,19,'You have acquired 362 XP and 19 SP.')
        self.events=[self.old]
        self.reviews=ReviewQueue()
        self.ctx=dict(level=26,normal=True,candidates=[dict(id='eye',name='Eye',pairs=[[382,19]])])
        self.records={'0':dict(id=None,name=None,method='unknown',xp=362,sp=19,context=self.ctx)}

    def test_correct_in_place_and_recompute_totals_and_identification(self):
        self.assertTrue(correct_counted_xp(self.events,self.reviews,self.records,0,self.old,382,19))
        self.assertEqual(totals_for(self.events)['You','XP / SP'],382)
        self.assertEqual(totals_for(self.events)['You','SP'],19)
        self.assertEqual(count_kills(self.events),1)
        self.assertEqual(self.events[0][0],self.old[0])
        self.assertEqual(self.records['0']['id'],'eye')
        self.assertEqual(self.records['0']['context'],self.ctx)
        with self.assertRaises(ValueError):
            correct_counted_xp(self.events,self.reviews,self.records,0,self.old,382,19)

    def test_manual_monster_assignment_is_preserved(self):
        self.records['0'].update(id='wolf',name='Wolf',method='manual')
        correct_counted_xp(self.events,self.reviews,self.records,0,self.old,382,19)
        self.assertEqual(self.records['0']['id'],'wolf')
        self.assertEqual(self.records['0']['xp'],382)

    def test_pending_review_and_invalid_amounts_cannot_change_event(self):
        self.reviews.add(self.old[0],'pending',event_index=0)
        with self.assertRaises(ValueError):
            correct_counted_xp(self.events,self.reviews,self.records,0,self.old,382,19)
        self.reviews.pending.clear()
        for xp,sp in [(0,19),(382,-1),(382.0,19)]:
            with self.assertRaises(ValueError):
                correct_counted_xp(self.events,self.reviews,self.records,0,self.old,xp,sp)
        self.assertEqual(self.events,[self.old])


class PixelConflictTests(unittest.TestCase):
    resolved=('line','You have acquired 362 XP and 19 SP.')

    def test_exact_pixel_disagreement_keeps_only_matching_sp(self):
        with patch('tracker.strict_reward',return_value=((382,19),[])):
            result=check_xp_pixel_conflict(None,self.resolved,[self.resolved[1]]*3)
        self.assertEqual(result[0],'sp_partial')
        self.assertIn('382 XP',result[1])
        self.assertIn('362 XP',result[1])

    def test_unavailable_or_agreeing_templates_keep_current_recognition(self):
        for verified in (None,((362,19),[])):
            with patch('tracker.strict_reward',return_value=verified):
                self.assertEqual(check_xp_pixel_conflict(None,self.resolved,[]),self.resolved)

    def test_both_fields_conflicting_are_not_counted(self):
        with patch('tracker.strict_reward',return_value=((382,18),[])):
            self.assertEqual(check_xp_pixel_conflict(None,self.resolved,[])[0],'uncertain:xp')
