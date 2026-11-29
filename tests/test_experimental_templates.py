import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from experimental_templates import load_readers, clear_cache


class TemplateFactoryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.addCleanup(clear_cache)
        self.path = Path(self.directory.name) / 'tahoma.ttf'
        self.path.write_bytes(b'fake font')
        self.digest = hashlib.sha256(b'fake font').hexdigest()

    def test_fingerprint_mismatch(self):
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            load_readers(self.path, 'wrong', 12, (140, 175))

    def test_invalid_parameters(self):
        for size, thresholds in [(5,(140,175)), (12,(175,140)), (12,(140,140)), (12,(0,175))]:
            with self.subTest(size=size, thresholds=thresholds):
                with self.assertRaises(ValueError):
                    load_readers(self.path,self.digest,size,thresholds)

    @patch('experimental_templates.ImageFont.truetype')
    @patch('experimental_templates.render_character')
    def test_cache(self, render, font):
        render.side_effect = lambda _, digit: np.full((2,int(digit)+1),255,dtype=np.uint8)
        first = load_readers(self.path,self.digest,12,(140,175))
        second = load_readers(self.path,self.digest,12,(140,175))
        self.assertIs(first,second)
        self.assertEqual(render.call_count,10)
        self.assertEqual(font.call_count,1)

    @patch('experimental_templates.ImageFont.truetype')
    @patch('experimental_templates.render_character')
    def test_collision_rejected(self, render, font):
        render.return_value = np.full((2,2),255,dtype=np.uint8)
        with self.assertRaisesRegex(ValueError,'one pixel'):
            load_readers(self.path,self.digest,12,(140,175))


if __name__ == '__main__':
    unittest.main()
