import tempfile
import unittest
from pathlib import Path
from appearance import load_mode, load_layout, save_mode

class WorkspaceLayoutTests(unittest.TestCase):
    def test_legacy_and_independent_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'appearance.json'
            path.write_text('{"mode":"light"}',encoding='utf-8')
            self.assertEqual(load_layout(path),'prestige')
            save_mode('light',path,layout='classic')
            self.assertEqual(load_layout(path),'classic')
            save_mode('dark',path)
            self.assertEqual(load_layout(path),'classic')
            self.assertEqual(load_mode(path),'dark')
    def test_invalid_layout(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'appearance.json'
            with self.assertRaises(ValueError):
                save_mode('dark',path,layout='unknown')
            self.assertFalse(path.exists())

    def test_malformed_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'appearance.json'
            for raw in ('{','[]','{"mode":[],"layout":"unknown"}'):
                path.write_text(raw,encoding='utf-8')
                self.assertEqual(load_mode(path),'dark')
                self.assertEqual(load_layout(path),'prestige')
