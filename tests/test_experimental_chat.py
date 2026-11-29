import unittest
from unittest.mock import patch
import numpy as np
from experimental_chat import recognise_experimental


class ExperimentalChatTests(unittest.TestCase):
    def setUp(self):
        self.row = np.zeros((20, 200, 3), dtype=np.uint8)
        self.readers = {('xp','Large'): (object(), object())}

    @patch('experimental_chat.recognise_mask')
    @patch('experimental_chat.recognise', return_value=(100, 5))
    def test_native_priority(self, native, experimental):
        self.assertEqual(recognise_experimental(self.row,'xp',self.readers), ((100,5),'native'))
        experimental.assert_not_called()

    @patch('experimental_chat.recognise', return_value=None)
    @patch('experimental_chat.recognise_mask', side_effect=[(100,5),(100,5)])
    def test_consensus(self, experimental, native):
        self.assertEqual(recognise_experimental(self.row,'xp',self.readers), ((100,5),'experimental'))

    @patch('experimental_chat.recognise', return_value=None)
    @patch('experimental_chat.recognise_mask', side_effect=[(100,5),(101,5)])
    def test_disagreement(self, experimental, native):
        self.assertEqual(recognise_experimental(self.row,'xp',self.readers), (None,'fallback'))

    @patch('experimental_chat.recognise', return_value=None)
    @patch('experimental_chat.recognise_mask', return_value=(100,))
    def test_multiple_sizes_rejected(self, experimental, native):
        readers = {('adena','Large'): (object(),object()), ('adena','Small'): (object(),object())}
        self.assertEqual(recognise_experimental(self.row,'adena',readers), (None,'fallback'))

    @patch('experimental_chat.recognise', return_value=None)
    @patch('experimental_chat.recognise_mask', side_effect=RuntimeError('reader failed'))
    def test_reader_failure(self, experimental, native):
        self.assertEqual(recognise_experimental(self.row,'xp',self.readers), (None,'fallback'))

    @patch('experimental_chat.recognise', return_value=None)
    @patch('experimental_chat.recognise_mask')
    def test_colour_isolation(self, experimental, native):
        self.assertEqual(recognise_experimental(self.row,'adena',self.readers), (None,'fallback'))
        experimental.assert_not_called()

    @patch('experimental_chat.recognise', return_value=None)
    def test_missing_readers_and_unsupported_kind(self, native):
        self.assertEqual(recognise_experimental(self.row,'xp',{}), (None,'fallback'))
        self.assertEqual(recognise_experimental(self.row,'shot',self.readers), (None,'fallback'))


if __name__ == '__main__':
    unittest.main()
