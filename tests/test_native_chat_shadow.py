import unittest
from unittest.mock import patch
import numpy as np
from window_capture import RegionFrame
from native_chat_shadow import ChatFrameFence,NativeChatShadow

CTX='background_obstructed'


def batch(seq,received,*,generation=0,rgb=None,tick=None):
    if rgb is None:rgb=np.ones((60,20,3),np.uint8)
    return RegionFrame(seq,received,seq if tick is None else tick,{'chat':rgb},generation)


class FrameFenceTests(unittest.TestCase):
    def test_latest_only_baselines_and_duplicate(self):
        f=ChatFrameFence(20,60)
        self.assertEqual(f.admit(batch(1,0.),.01,CTX)[0],'baseline')
        self.assertEqual(f.admit(batch(1,0.),.02,CTX)[0],'no_new_frame')
        self.assertEqual(f.admit(batch(5,.1),.11,CTX)[0],'new_frame')
        self.assertEqual(f.admit(batch(6,.2,generation=1),.21,CTX)[0],'baseline')

    def test_pause_fence_rejects_pre_resume_pixels(self):
        f=ChatFrameFence(20,60)
        f.admit(batch(1,0.),.01,CTX)
        f.interrupt(.2)
        self.assertEqual(f.admit(batch(2,.15),.21,CTX)[0],'expired')
        self.assertEqual(f.admit(batch(3,.22),.23,CTX)[0],'baseline')

    def test_expiry_and_context_change(self):
        f=ChatFrameFence(20,60)
        f.admit(batch(1,0.),.01,CTX)
        self.assertEqual(f.admit(None,.6,CTX)[0],'expired')
        self.assertEqual(f.admit(batch(2,.61),.62,CTX)[0],'baseline')
        self.assertEqual(f.admit(batch(3,.63),.64,'focused')[0],'baseline')

    def test_duplicate_cannot_bridge_context_change(self):
        f=ChatFrameFence(20,60)
        original=batch(1,0.)
        self.assertEqual(f.admit(original,.01,CTX)[0],'baseline')
        self.assertEqual(f.admit(original,.02,'focused')[0],'context_reset')
        self.assertEqual(f.admit(batch(2,.015),.03,CTX)[0],'expired')
        self.assertEqual(f.admit(batch(3,.04),.05,CTX)[0],'baseline')

    def test_regressed_and_invalid_frames(self):
        f=ChatFrameFence(20,60)
        f.admit(batch(3,0.),.01,CTX)
        self.assertEqual(f.admit(batch(4,.1,tick=2),.11,CTX)[0],'regression')
        self.assertEqual(f.admit(batch(5,.2,rgb=np.zeros((3,3,3),np.uint8)),.21,CTX)[0],'invalid')
        self.assertEqual(f.admit(batch(6,.22),.23,CTX)[0],'baseline')


class ShadowTests(unittest.TestCase):
    def test_exact_positive_overlap_and_reset(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'})
        rng=np.random.default_rng(13)
        rows=rng.random((5,12,20))>.5
        a,b=rows[:4],rows[1:]
        rgb=np.ones((60,20,3),np.uint8)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(a,None),(b,None),(a,None)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            self.assertEqual(s.last_observation,'row_baseline')
            s.observe(batch(2,.1,rgb=rgb+1),.11,CTX)
            s.observe(batch(3,.2,rgb=rgb+1),.21,CTX)
            s.observe(batch(4,.3,generation=1,rgb=rgb),.31,CTX)
        self.assertEqual(s.report()['observed_new_rows'],1)
        self.assertEqual(s.report()['row_baselines'],2)
        self.assertEqual(s.last_observation,'row_baseline')
        self.assertEqual(s.report()['identical_rgb'],1)

    def test_failed_delivery_is_not_valid_observation(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},deliver_rows=True)
        rgb=np.ones((60,20,3),np.uint8)
        masks=np.ones((4,12,20),bool)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',return_value=(masks,None)),patch(
                'native_chat_shadow.overlap',return_value=1),patch(
                'native_chat_shadow.exact_unique_overlap',return_value=True),patch(
                'native_chat_shadow.detached_rows',side_effect=ValueError()):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            self.assertIsNone(s.observe(batch(2,.1,rgb=rgb+1),.11,CTX))
        self.assertEqual(s.last_observation,'delivery_failed')
        self.assertEqual(s.report()['delivery_failed_rows'],1)

    def test_fuzzy_stationary_match_is_a_gap(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'})
        rgb=np.ones((60,20,3),np.uint8)
        old=np.ones((4,12,20),bool)
        changed=old.copy();changed[-1,0,0]=False
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,None),(changed,None),(changed,None)]),patch(
                'native_chat_shadow.overlap',return_value=0):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            s.observe(batch(2,.1,rgb=rgb+1),.11,CTX)
            self.assertEqual(s.last_observation,'overlap_gap')
            s.observe(batch(3,.2,rgb=rgb+2),.21,CTX)
            self.assertEqual(s.last_observation,'valid')
        self.assertEqual(s.report()['ambiguous_stationary_overlap'],1)
        self.assertEqual(s.report()['stationary_overlap'],1)
        self.assertNotIn('observed_new_rows',s.report())

    def test_harmless_phase_jitter_preserves_exact_overlap(self):
        # Both phase 0 and 1 have four complete bands at this height.
        s=NativeChatShadow({'width':20,'height':62},15,{'item':'#00FF00'})
        rgb=np.ones((62,20,3),np.uint8)
        masks=np.random.default_rng(13).random((5,15,20))>.5
        # Re-measure after two seconds while the frame fence remains fresh.
        with patch('native_chat_shadow.row_alignment',side_effect=[(15,0,True),(15,1,True)]),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(masks[:4],None),(masks[1:],None)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            for seq in range(2,7):
                t=(seq-1)*.35
                s.observe(batch(seq,t,rgb=rgb),t+.01,CTX)
            s.observe(batch(7,2.1,rgb=rgb+1),2.11,CTX)
        self.assertEqual(s.report()['alignment_jitter_stabilized'],1)
        self.assertEqual(s.report()['observed_new_rows'],1)
        self.assertEqual(s.alignment[:2],(15,0))

    def test_live_phase_jitter_checks_only_reassigned_scanlines(self):
        from chat_style import stabilize_alignment
        colours={'item':'#00FF00'}
        old=np.zeros((113,345,3),np.uint8);new=old.copy()
        # Evidence layout: phase 13 -> 14 at pitch 18; y13+18k
        # is blank, but the adjacent y14 may contain palette ink.
        old[14,20:32]=[0,255,0];new[14,20:32]=[0,255,0]
        previous=(18,13,True);measured=(18,14,True)
        self.assertEqual(stabilize_alignment(previous,measured,new,old,colours),measured)
        self.assertEqual(stabilize_alignment(previous,measured,new,old,colours,
                                            exact_reassigned=True),previous)
        for frame in (new,old):
            frame[31,20]=[0,255,0]
            self.assertEqual(stabilize_alignment(previous,measured,new,old,colours,
                                                exact_reassigned=True),measured)
            frame[31,20]=0
        new[-1,20:30]=[0,255,0]
        self.assertEqual(stabilize_alignment(previous,measured,new,old,colours,
                                            exact_reassigned=True),measured)
        self.assertEqual(stabilize_alignment(previous,(19,14,True),new,old,colours,
                                            exact_reassigned=True),(19,14,True))

    def test_live_tolerated_scroll_delivers_only_new_rows_without_wrap_proof(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},
                           deliver_rows=True,live_overlap=True,comparison_evidence=True)
        rgb=np.ones((60,20,3),np.uint8)
        rng=np.random.default_rng(21)
        masks=rng.random((5,15,20))>.5
        old=masks[:4].copy();new=masks[1:].copy()
        new[0,0,0]=not new[0,0,0]
        rows=np.stack([np.full((15,20,3),i,np.uint8) for i in range(4)])
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,rows),(new,rows)]):
            self.assertIsNone(s.observe(batch(1,0.,rgb=rgb),.01,CTX))
            d=s.observe(batch(2,.1,rgb=rgb+1),.11,CTX)
        self.assertIsNotNone(d)
        self.assertEqual(len(d.rows),1)
        self.assertTrue(np.array_equal(d.rows[0],rows[-1]))
        self.assertIsNone(d.continuity)
        self.assertIsNone(d.predecessor)
        self.assertEqual(s.report()['tolerated_positive_overlap'],1)
        self.assertEqual(s.last_comparison[3:],('tolerated_positive',1))

    def test_live_tolerated_stationary_never_delivers_rows(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},
                           deliver_rows=True,live_overlap=True)
        rgb=np.ones((60,20,3),np.uint8)
        old=np.random.default_rng(23).random((4,15,20))>.5
        changed=old.copy();changed[0,0,0]=not changed[0,0,0]
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,np.zeros((4,15,20,3),np.uint8)),(changed,np.zeros((4,15,20,3),np.uint8))]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            before=s.continuity
            self.assertIsNone(s.observe(batch(2,.1,rgb=rgb+1),.11,CTX))
        self.assertEqual(s.last_observation,'stationary_tolerated')
        self.assertGreater(s.continuity,before)
        self.assertNotIn('observed_new_rows',s.report())

    def test_live_no_overlap_still_rejects(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},
                           deliver_rows=True,live_overlap=True)
        rgb=np.ones((60,20,3),np.uint8)
        old=np.ones((4,15,20),bool);new=np.zeros_like(old)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,None),(new,None)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            self.assertIsNone(s.observe(batch(2,.1,rgb=rgb+1),.11,CTX))
        self.assertEqual(s.last_observation,'overlap_gap')
        self.assertNotIn('observed_new_rows',s.report())

    def test_live_repeat_recovery_uses_real_desktop_anchor_algorithm(self):
        from chat_style import CUSTOM_COLOURS
        def mask(kind):
            out=np.zeros((15,32),bool);out[3:7,kind*8:(kind+1)*8]=True
            return out
        a,b,shot=(mask(i) for i in range(3))
        old=np.array([a,b]+[shot]*30);new=np.array([b]+[shot]*31)
        rows=np.zeros((*new.shape,3),np.uint8)
        for i,m in enumerate(new):
            rows[i][m]=(0,170,255) if np.array_equal(m,shot) else (176,155,121)
        rgb=np.ones((480,32,3),np.uint8)
        s=NativeChatShadow({'width':32,'height':480},15,CUSTOM_COLOURS,
                           deliver_rows=True,live_overlap=True)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,rows),(new,rows)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            d=s.observe(batch(2,.1,rgb=rgb+1),.11,CTX)
            self.assertIsNotNone(d)
            self.assertEqual(len(d.rows),1)
            self.assertEqual(s.report()['anchored_consumable_corrections'],1)
            self.assertIsNone(s.observe(batch(3,.2,rgb=rgb+1),.21,CTX))
        self.assertEqual(s.report()['observed_new_rows'],1)

    def test_live_unresolved_transient_recovers_from_last_good_baseline(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},
                           deliver_rows=True,live_overlap=True)
        rgb=np.ones((60,20,3),np.uint8)
        masks=np.random.default_rng(31).random((5,15,20))>.5
        old,new=masks[:4],masks[1:]
        rows=np.zeros((4,15,20,3),np.uint8)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,rows),(np.zeros_like(old),rows),(new,rows)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            self.assertIsNone(s.observe(batch(2,.1,rgb=rgb+1),.11,CTX))
            np.testing.assert_array_equal(s.old,old)
            d=s.observe(batch(3,.2,rgb=rgb+2),.21,CTX)
        self.assertEqual(len(d.rows),1)
        self.assertEqual(s.report()['overlap_retries'],1)
        self.assertEqual(s.report()['overlap_recoveries'],1)
        self.assertIsNone(d.predecessor)
        self.assertIsNone(d.continuity)

    def test_live_retry_is_bounded_and_never_bridges_source_generation(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},
                           deliver_rows=True,live_overlap=True)
        rgb=np.ones((60,20,3),np.uint8)
        old=np.ones((4,15,20),bool);new=np.zeros_like(old)
        rows=np.zeros((4,15,20,3),np.uint8)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,rows)]+[(new,rows)]*4+[(old,rows)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            for seq in range(2,6):
                t=(seq-1)*.1
                self.assertIsNone(s.observe(batch(seq,t,rgb=rgb+seq),t+.01,CTX))
            self.assertEqual(s.report()['overlap_retries'],3)
            self.assertEqual(s.report()['overlap_resyncs'],1)
            np.testing.assert_array_equal(s.old,new)
            self.assertIsNone(s.observe(batch(6,.45,generation=1,rgb=rgb),.46,CTX))
        self.assertEqual(s.last_observation,'row_baseline')
        self.assertNotIn('observed_new_rows',s.report())

    def test_live_retry_cannot_recover_after_original_receipt_expires(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},
                           deliver_rows=True,live_overlap=True)
        rgb=np.ones((60,20,3),np.uint8)
        masks=np.random.default_rng(41).random((5,15,20))>.5
        old,new=masks[:4],masks[1:]
        rows=np.zeros((4,15,20,3),np.uint8)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(old,rows),(np.zeros_like(old),rows),(new,rows)]):
            s.observe(batch(1,0.,rgb=rgb),.01,CTX)
            self.assertIsNone(s.observe(batch(2,.3,rgb=rgb+1),.31,CTX))
            self.assertIsNone(s.observe(batch(3,.6,rgb=rgb+2),.61,CTX))
        self.assertEqual(s.last_observation,'row_baseline')
        self.assertEqual(s.report()['overlap_baseline_expired'],1)
        self.assertNotIn('observed_new_rows',s.report())

    def test_no_rows_when_alignment_unconfirmed(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'})
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,False)):
            s.observe(batch(1,0.),.01,CTX)
        self.assertEqual(s.report()['unconfirmed_alignment'],1)
        self.assertNotIn('observed_new_rows',s.report())


if __name__=='__main__':unittest.main()
