"""Local region continuity must survive latest-only frame replacement."""
import unittest
import numpy as np
from window_capture import WindowCapture
from shared_capture_reader import SharedCaptureReader
from test_window_capture import fixture, FakeCapture


class OptionalCaptureTests(unittest.TestCase):
    def test_optional_black_is_withheld_and_recovers_with_new_epoch(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture,optional_regions=('hp',)) as source:
            source.capture.push(pixels,1)
            first=source.read()
            bad=pixels.copy();bad[30:32,30:32]=0
            source.capture.push(bad,2)
            partial=source.read()
            self.assertEqual(partial.unavailable,frozenset(('hp',)))
            self.assertEqual(set(partial.crops),{'chat'})
            self.assertEqual(partial.generation,first.generation)
            self.assertEqual(partial.region_epochs['hp'],1)
            source.capture.push(pixels,3)
            restored=source.read()
            self.assertEqual(restored.region_epochs['hp'],2)
            self.assertFalse(restored.unavailable)
            self.assertEqual(source.buffer.report()['partial_batches'],1)

    def test_required_black_still_invalidates(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture,optional_regions=('hp',)) as source:
            source.capture.push(pixels,1)
            source.capture.push(np.zeros_like(pixels),2)
            self.assertIsNone(source.read())
            self.assertEqual(source.buffer.report()['black_region'],1)

    def test_optional_policy_must_leave_required_region(self):
        api,target,regions,pixels=fixture()
        for optional in (('unknown',),('chat','hp')):
            with self.assertRaises(ValueError):
                WindowCapture(api,target,regions,factory=FakeCapture,optional_regions=optional)

    def test_missed_disappearance_still_resets_only_dependent_consumer(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture,optional_regions=('hp',)) as source:
            reader=SharedCaptureReader(source,{'chat':['chat'],'vitals':['hp']})
            source.capture.push(pixels,1)
            self.assertTrue(all(d.status=='baseline' for d in reader.poll().values()))
            bad=pixels.copy();bad[30:32,30:32]=0
            source.capture.push(bad,2)
            source.capture.push(pixels,3)
            result=reader.poll()
            self.assertEqual(result['chat'].status,'new_frame')
            self.assertEqual(result['chat'].skipped,1)
            self.assertEqual(result['vitals'].status,'baseline')

    def test_missing_optional_region_not_delivered_even_when_group_due_later(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture,optional_regions=('hp',)) as source:
            reader=SharedCaptureReader(source,{'chat':['chat'],'vitals':['hp'],'combined':['chat','hp']})
            source.capture.push(pixels,1);reader.poll()
            bad=pixels.copy();bad[30:32,30:32]=0
            source.capture.push(bad,2)
            self.assertEqual(reader.poll(['chat'])['chat'].status,'new_frame')
            result=reader.poll(['vitals','combined'])
            self.assertTrue(all(d.status=='unavailable' and d.crops is None for d in result.values()))
            source.capture.push(pixels,3)
            result=reader.poll()
            self.assertEqual(result['chat'].status,'new_frame')
            self.assertEqual(result['vitals'].status,'baseline')
            self.assertEqual(result['combined'].status,'baseline')

    def test_duplicate_tick_cannot_advance_local_epoch(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture,optional_regions=('hp',)) as source:
            source.capture.push(pixels,1)
            bad=pixels.copy();bad[30:32,30:32]=0
            source.capture.push(bad,1)
            self.assertFalse(source.read().unavailable)
            self.assertEqual(source.read().region_epochs,{})
            self.assertEqual(source.buffer.report()['duplicate'],1)


if __name__=='__main__':unittest.main()
