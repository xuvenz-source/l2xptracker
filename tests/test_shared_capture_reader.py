import unittest
from unittest.mock import Mock
import numpy as np
from window_capture import RegionFrame
from shared_capture_reader import SharedCaptureReader


def batch(sequence, generation=0, missing=None):
    crops = {name: np.full((2, 2, 3), sequence, dtype=np.uint8)
             for name in ('chat', 'hp', 'mp', 'target')}
    if missing: del crops[missing]
    for crop in crops.values(): crop.setflags(write=False)
    return RegionFrame(sequence, float(sequence), sequence * 10, crops, generation)


class SharedReaderTests(unittest.TestCase):
    def setUp(self):
        self.source = Mock()
        self.reader = SharedCaptureReader(self.source, {
            'chat': ['chat'], 'vitals': ['hp', 'mp'], 'target': ['target']})

    def test_single_read_coherent_groups_no_pixel_copy(self):
        frame = batch(1)
        self.source.read.return_value = frame
        results = self.reader.poll()
        self.source.read.assert_called_once_with()
        for delivery in results.values():
            self.assertEqual(delivery.status, 'baseline')
            self.assertEqual((delivery.sequence, delivery.generation,
                              delivery.received_at, delivery.source_tick), (1, 0, 1., 10))
        self.assertIs(results['vitals'].crops['hp'], frame.crops['hp'])
        self.assertFalse(results['vitals'].crops['hp'].flags.writeable)
        with self.assertRaises(TypeError):
            results['vitals'].crops['hp'] = None

    def test_independent_cadence_no_duplicate_delivery(self):
        self.source.read.return_value = batch(1)
        self.reader.poll()
        self.source.read.return_value = batch(2)
        self.assertEqual(self.reader.poll(['vitals'])['vitals'].status, 'new_frame')
        self.assertEqual(self.reader.poll(['vitals'])['vitals'].status, 'no_new_frame')
        self.source.read.return_value = batch(4)
        result = self.reader.poll()
        self.assertEqual(result['chat'].skipped, 2)
        self.assertEqual(result['vitals'].skipped, 1)
        self.assertEqual(result['target'].skipped, 2)

    def test_generation_resets_even_consumers_not_due(self):
        self.source.read.return_value = batch(1)
        self.reader.poll()
        self.source.read.return_value = batch(2, 1)
        self.assertEqual(self.reader.poll(['chat'])['chat'].status, 'baseline')
        self.assertEqual(self.reader.poll(['target'])['target'].status, 'baseline')

    def test_unavailable_empty_poll_resets_all(self):
        self.source.read.return_value = batch(1)
        self.reader.poll()
        self.source.read.return_value = None
        self.assertEqual(self.reader.poll([]), {})
        self.source.read.return_value = batch(3)
        self.assertTrue(all(d.status == 'baseline' for d in self.reader.poll().values()))

    def test_pause_never_reads_source_resume_is_baseline(self):
        self.source.read.return_value = batch(1)
        self.reader.poll()
        self.source.reset_mock()
        self.assertEqual(self.reader.poll(['chat'], paused=True)['chat'].status, 'paused')
        self.source.read.assert_not_called()
        self.source.read.return_value = batch(2)
        self.assertTrue(all(d.status == 'baseline' for d in self.reader.poll().values()))

    def test_partial_batch_exception_and_regression_fail_closed(self):
        self.source.read.return_value = batch(4)
        self.reader.poll()
        self.source.read.return_value = batch(3)
        self.assertEqual(self.reader.poll(['chat'])['chat'].status, 'unavailable')
        self.source.read.return_value = batch(5, missing='mp')
        self.assertEqual(self.reader.poll(['chat'])['chat'].status, 'unavailable')
        self.source.read.side_effect = RuntimeError('native failure')
        self.assertEqual(self.reader.poll(['chat'])['chat'].status, 'unavailable')

    def test_invalid_groups_and_consumer_requests(self):
        for invalid in ({}, {'chat': []}, {'chat': 'chat'}, {'chat': ['chat', 'chat']}):
            with self.assertRaises(ValueError): SharedCaptureReader(self.source, invalid)
        for due in (['unknown'], ['chat', 'chat']):
            with self.assertRaises(ValueError): self.reader.poll(due)
        self.source.read.assert_not_called()


if __name__ == '__main__':
    unittest.main()
