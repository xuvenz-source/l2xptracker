import unittest
from unittest.mock import Mock,patch
import numpy as np
from window_capture import RegionFrame
from native_row_preview import detached_rows, NativeRowPreview, native_outcome
from native_chat_shadow import NativeChatShadow,ChatFrameFence

CTX='background_obstructed'


class NativePreviewTests(unittest.TestCase):
    def sample(self):
        rows=np.ones((5,15,20,3),np.uint8)
        batch=RegionFrame(7,.1,8,{},2)
        return rows,batch

    def test_detached_readonly_rows_and_metadata(self):
        rows,batch=self.sample()
        delivered=detached_rows(batch,CTX,rows,2)
        rows[:]=0
        self.assertEqual(delivered.rows.shape,(2,15,20,3))
        self.assertTrue(delivered.rows.all())
        self.assertFalse(delivered.rows.flags.writeable)
        self.assertEqual((delivered.sequence,delivered.generation,delivered.context),(7,2,CTX))
        with self.assertRaises(ValueError):detached_rows(batch,CTX,rows,4)

    def test_predecessor_is_detached_and_not_a_new_row(self):
        rows,batch=self.sample()
        rows[2]=7;rows[3]=8;rows[4]=9
        d=detached_rows(batch,CTX,rows,2,continuity=3)
        rows[:]=0
        self.assertEqual(d.continuity,3)
        self.assertTrue((d.predecessor==7).all())
        self.assertFalse(d.predecessor.flags.writeable)
        self.assertEqual(len(d.rows),2)
        self.assertTrue((d.rows[0]==8).all())
        self.assertIsNone(detached_rows(batch,CTX,rows,2).predecessor)

    def test_shadow_bridge_changes_across_generation_reset(self):
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},deliver_rows=True)
        rng=np.random.default_rng(19)
        mask=rng.random((6,15,20))>.5
        rgb=np.ones((60,20,3),np.uint8)
        rows=np.ones((4,15,20,3),np.uint8)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[
                    (mask[:4],rows),(mask[1:5],rows),(mask[:4],rows),(mask[1:5],rows)]):
            self.assertIsNone(s.observe(RegionFrame(1,0.,1,{'chat':rgb}),.01,CTX))
            first=s.observe(RegionFrame(2,.1,2,{'chat':rgb+1}),.11,CTX)
            self.assertIsNone(s.observe(RegionFrame(3,.2,3,{'chat':rgb},1),.21,CTX))
            second=s.observe(RegionFrame(4,.3,4,{'chat':rgb+1},1),.31,CTX)
        self.assertIsNotNone(first.predecessor)
        self.assertNotEqual(first.continuity,second.continuity)

    def test_budget_duplicate_and_no_text(self):
        rows,batch=self.sample()
        reader=Mock(return_value=('xp','candidate'))
        preview=NativeRowPreview({},reader=reader,limit=1)
        delivery=detached_rows(batch,CTX,rows,2)
        preview.observe(delivery);preview.observe(delivery)
        self.assertEqual(reader.call_count,1)
        self.assertEqual(preview.report()['counts'],dict(attempted_rows=1,xp_candidate=1,
            budget_skipped_rows=1,duplicate_batches=1))

    def test_native_disagreement_is_only_diagnostic(self):
        row=np.ones((15,20,3),np.uint8)
        with patch('native_row_preview.row_group',return_value=('xp',)),patch(
                'native_row_preview.reward_mask_reader'),patch(
                'native_row_preview.small_reward',return_value='one'),patch(
                'native_row_preview.native_reward',return_value='two'):
            self.assertEqual(native_outcome(row,{'xp':'#FF00FF'}),('xp','conflict'))

    def test_reader_failure_and_unexpected_label_are_bounded(self):
        rows,batch=self.sample()
        preview=NativeRowPreview({},reader=Mock(side_effect=[RuntimeError('private'),('secret','text')]))
        preview.observe(detached_rows(batch,CTX,rows,2))
        self.assertEqual(preview.report()['counts'],dict(attempted_rows=2,reader_errors=2))

    def test_only_exact_new_rows_reach_preview(self):
        preview=Mock()
        s=NativeChatShadow({'width':20,'height':60},15,{'item':'#00FF00'},preview=preview)
        rng=np.random.default_rng(13)
        mask=rng.random((5,15,20))>.5
        rgb=np.ones((60,20,3),np.uint8)
        rows=np.ones((4,15,20,3),np.uint8)
        with patch('native_chat_shadow.row_alignment',return_value=(15,0,True)),patch(
                'native_chat_shadow.bottom_clipped',return_value=False),patch(
                'native_chat_shadow.aligned_rows',side_effect=[(mask[:4],rows),(mask[1:],rows),(mask[:4],rows)]):
            s.observe(RegionFrame(1,0.,1,{'chat':rgb}),.01,CTX)
            s.observe(RegionFrame(2,.1,2,{'chat':rgb+1}),.11,CTX)
            s.observe(RegionFrame(3,.2,3,{'chat':rgb},1),.21,CTX)
        preview.observe.assert_called_once()
        self.assertEqual(preview.observe.call_args.args[0].rows.shape[0],1)

    def test_context_interrupt_without_delivery(self):
        f=ChatFrameFence(20,60);rgb=np.ones((60,20,3),np.uint8)
        f.admit(RegionFrame(1,0.,1,{'chat':rgb}),.01,CTX)
        self.assertEqual(f.admit(None,.05,'focused')[0],'context_reset')
        self.assertEqual(f.admit(RegionFrame(2,.04,2,{'chat':rgb}),.06,CTX)[0],'expired')
        self.assertEqual(f.admit(RegionFrame(3,.07,3,{'chat':rgb}),.08,CTX)[0],'baseline')


if __name__=='__main__':unittest.main()
