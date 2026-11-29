import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import settings


def calibration(title):
    return dict(schema=1,title=title,window_class='Game',width=800,height=600,
                pitch=16,region=dict(left=0,top=0,width=400,height=100))


class AtomicSettingsTests(unittest.TestCase):
    def test_failed_replace_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json'
            settings.save(calibration('Original'),path)
            before=path.read_bytes()
            with patch('settings.os.replace',side_effect=OSError('simulated failure')):
                with self.assertRaises(OSError):
                    settings.save(calibration('Replacement'),path)
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(list(path.parent.iterdir()),[path])
            self.assertEqual(settings.load(path)['title'],'Original')

    def test_successful_replace_keeps_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'settings.json'
            settings.save(calibration('Original'),path)
            replacement=calibration('New')
            replacement['hud_position']=[50,100]
            settings.save(replacement,path)
            self.assertEqual(settings.load(path),replacement)
            self.assertEqual(list(path.parent.iterdir()),[path])
