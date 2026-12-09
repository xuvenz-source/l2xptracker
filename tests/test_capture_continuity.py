import unittest
import numpy as np
from capture_continuity import SweepCaptureBuffer,exact_unique_overlap,MAX_WAIT
from chat_style import CUSTOM_COLOURS,palette_union
from test_wrapped_sweeper import pair

def masks(rows):return np.array([palette_union(row,CUSTOM_COLOURS,25) for row in rows])

def row(marker):
    rgb=np.zeros((17,345,3),np.uint8)
    rgb[3:11,10:10+marker]=(255,0,255)
    return rgb

class CaptureContinuityTests(unittest.TestCase):
    def setUp(self):
        self.a,self.b=pair()
        self.old=np.array([row(20),row(30),row(40),row(50)])
        self.prefix=np.array([*self.old[1:],self.a])
        self.complete=np.array([*self.prefix[1:],self.b])
        self.buffer=SweepCaptureBuffer()

    def feed(self,stamp,time,old,new,shift=1,continuous=True):
        return self.buffer.observe(stamp,time,new,masks(old),masks(new),shift,CUSTOM_COLOURS,continuous)

    def hold(self):
        self.assertEqual(self.feed('first',0,self.old,self.prefix),[])
        self.assertIsNotNone(self.buffer.pending)

    def test_continuous_frames_join_once_and_preserve_original_timestamp(self):
        self.hold()
        self.assertEqual(self.feed(None,.1,self.prefix,self.prefix,0),[])
        jobs=self.feed('second',.2,self.prefix,self.complete)
        self.assertEqual(len(jobs),1);self.assertEqual(jobs[0][0],'first')
        np.testing.assert_array_equal(jobs[0][1],[self.a,self.b])
        self.assertEqual(self.buffer.flush(),[])

    def test_two_new_rows_preserve_remaining_reward_timestamp(self):
        self.hold()
        last=row(60)
        new=np.array([*self.prefix[2:],self.b,last])
        jobs=self.feed('second',.1,self.prefix,new,2)
        self.assertEqual([j[0] for j in jobs],['first','second'])
        np.testing.assert_array_equal(jobs[0][1],[self.a,self.b])
        np.testing.assert_array_equal(jobs[1][1],[last])

    def test_timeout_and_discontinuity_release_independently(self):
        for time,continuous in ((MAX_WAIT+.1,True),(.1,False)):
            self.buffer=SweepCaptureBuffer();self.hold()
            jobs=self.feed('second',time,self.prefix,self.complete,continuous=continuous)
            self.assertEqual([j[0] for j in jobs],['first','second'])
            np.testing.assert_array_equal(jobs[0][1],[self.a])
            np.testing.assert_array_equal(jobs[1][1],[self.b])

    def test_changed_predecessor_even_with_same_binary_mask_is_not_linked(self):
        self.hold()
        changed=self.complete.copy()
        changed[-2,0,0]=(1,1,1)
        self.assertTrue(np.array_equal(masks(changed),masks(self.complete)))
        jobs=self.feed('second',.1,self.prefix,changed)
        self.assertEqual(len(jobs),2)
        self.assertEqual([len(j[1]) for j in jobs],[1,1])

    def test_nonunique_overlap_abstains(self):
        old=np.ones((4,2,2),bool)
        self.assertFalse(exact_unique_overlap(old,old,1))
        self.assertFalse(exact_unique_overlap(old,old,0))
        self.assertTrue(exact_unique_overlap(masks(self.prefix),masks(self.complete),1))

    def test_pause_or_stop_flushes_once_and_copies_pixels(self):
        self.hold()
        self.prefix[-1]=0
        jobs=self.buffer.flush()
        np.testing.assert_array_equal(jobs[0][1],[self.a])
        self.assertEqual(self.buffer.flush(),[])
        jobs=self.feed('second',.1,self.prefix,self.complete)
        self.assertEqual(len(jobs),1)
        np.testing.assert_array_equal(jobs[0][1],[self.b])

    def test_zero_shift_change_flushes_even_before_deadline(self):
        self.hold()
        changed=self.prefix.copy();changed[0,3,10]=0
        jobs=self.feed(None,.1,self.prefix,changed,0)
        self.assertEqual(len(jobs),1)
        np.testing.assert_array_equal(jobs[0][1],[self.a])
        self.assertIsNone(self.buffer.pending)

    def test_unconfirmed_capture_does_not_hold_prefix(self):
        jobs=self.feed('first',0,self.old,self.prefix,continuous=False)
        self.assertEqual(len(jobs),1)
        np.testing.assert_array_equal(jobs[0][1],[self.a])
        self.assertIsNone(self.buffer.pending)

    def test_different_immediate_next_row_releases_prefix(self):
        self.hold()
        new=np.array([*self.prefix[1:],row(60)])
        jobs=self.feed('second',.1,self.prefix,new)
        self.assertEqual([j[0] for j in jobs],['first','second'])
        np.testing.assert_array_equal(jobs[0][1],[self.a])
        np.testing.assert_array_equal(jobs[1][1],[new[-1]])

    def test_nonexact_initial_overlap_never_holds_prefix(self):
        changed=self.prefix.copy()
        changed[0,3,10]=0
        jobs=self.feed('first',0,self.old,changed)
        self.assertEqual(len(jobs),1)
        np.testing.assert_array_equal(jobs[0][1],[self.a])
        self.assertIsNone(self.buffer.pending)

    def test_join_and_next_prefix_share_one_exact_overlap_check(self):
        from unittest.mock import patch
        self.hold()
        # Two new rows: finish the old wrapped reward and hold the next prefix.
        new=np.array([*self.prefix[2:],self.b,self.a])
        with patch('capture_continuity.exact_unique_overlap',wraps=exact_unique_overlap) as verify:
            jobs=self.feed('second',.1,self.prefix,new,2)
            self.assertEqual(len(jobs),1)
            np.testing.assert_array_equal(jobs[0][1],[self.a,self.b])
            self.assertEqual(jobs[0][0],'first')
            self.assertEqual(verify.call_count,1)
        self.assertIsNotNone(self.buffer.pending)
        self.assertEqual(self.buffer.pending[0],'second')
        np.testing.assert_array_equal(self.buffer.flush()[0][1],[self.a])

    def test_changed_raw_predecessor_avoids_unnecessary_exact_search(self):
        from unittest.mock import patch
        self.hold()
        changed=self.complete.copy();changed[-2,0,0]=(1,1,1)
        with patch('capture_continuity.exact_unique_overlap',wraps=exact_unique_overlap) as verify:
            jobs=self.feed('second',.1,self.prefix,changed)
            self.assertEqual(len(jobs),2)
            verify.assert_not_called()
        self.assertIsNone(self.buffer.pending)

    def test_opted_in_wrapped_job_preserves_both_original_capture_contexts(self):
        first=('2026-12-09T10:00:00',16,(17,14,True),False,85,345)
        second=('2026-12-09T10:00:01',16,(17,14,True),False,85,345)
        def feed(stamp,time,old,new,context):
            return self.buffer.observe(stamp,time,new,masks(old),masks(new),1,CUSTOM_COLOURS,True,context=context)
        self.assertEqual(feed('first',0,self.old,self.prefix,first),[])
        jobs=feed('second',.1,self.prefix,self.complete,second)
        self.assertEqual(len(jobs),1)
        self.assertEqual(jobs[0][0],'first')
        np.testing.assert_array_equal(jobs[0][1],[self.a,self.b])
        self.assertEqual(jobs[0][2],((1,first),(1,second)))
        self.assertIsNone(self.buffer.pending_context)

    def test_deferred_prefix_flush_does_not_adopt_later_context(self):
        first=('2026-12-09T10:00:00',16,(17,14,True),False,85,345)
        self.buffer.observe('first',0,self.prefix,masks(self.old),masks(self.prefix),1,CUSTOM_COLOURS,True,context=first)
        job=self.buffer.flush()[0]
        self.assertEqual(job[2],((1,first),))
        self.assertEqual(self.buffer.flush(),[])
        self.assertIsNone(self.buffer.pending_context)
        jobs=self.feed('next',.1,self.prefix,self.complete)
        self.assertEqual(len(jobs[0]),2)
