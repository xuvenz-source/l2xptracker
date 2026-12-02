import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZIP_DEFLATED

from package_inventory import package_inventory
import status_telemetry as telemetry


class PackageInventoryTests(unittest.TestCase):
    def test_counts_actual_zip_entries_by_component(self):
        files = {
            'ocr/tessdata/eng.traineddata': b'a' * 1000,
            'ocr/tesseract.exe': b'b' * 300,
            '_internal/updater/helper.exe': b'c' * 200,
            '_internal/python312.dll': b'd' * 500,
            'Third-party notices/notice.txt': b'e' * 10,
            'Tracker.exe': b'f' * 100,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'portable.zip'
            with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
                archive.writestr('Tracker/diagnostics/', b'')
                for name, data in files.items():
                    archive.writestr('Tracker/' + name, data)
            result = package_inventory(path, largest=2)
            with ZipFile(path) as archive:
                compressed = sum(e.compress_size for e in archive.infolist() if not e.is_dir())
            self.assertEqual(result['totals'], dict(files=6,
                installed_bytes=sum(map(len, files.values())), compressed_bytes=compressed))
            self.assertEqual(result['groups']['updater']['installed_bytes'], 200)
            self.assertEqual(result['groups']['application/runtime']['installed_bytes'], 500)
            self.assertEqual(result['groups']['ocr/tessdata']['files'], 1)
            self.assertEqual([x['path'] for x in result['largest_installed']],
                ['ocr/tessdata/eng.traineddata', '_internal/python312.dll'])
            self.assertEqual(len(result['largest_compressed']), 2)
            self.assertEqual(sum(x['files'] for x in result['groups'].values()), 6)


class MemoryBindingTests(unittest.TestCase):
    def tearDown(self):
        telemetry._memory_api.cache_clear()

    def test_bind_once_but_read_fresh_memory(self):
        telemetry._memory_api.cache_clear()
        kernel = Mock()
        psapi = Mock()
        def read(handle, pointer, size):
            pointer._obj.WorkingSetSize = 100 + psapi.GetProcessMemoryInfo.call_count
            return True
        psapi.GetProcessMemoryInfo.side_effect = read
        with patch.object(telemetry.os, 'name', 'nt'), patch.object(
                telemetry.c, 'WinDLL', side_effect=[kernel, psapi], create=True) as dll:
            self.assertEqual(telemetry.working_set(), 101)
            self.assertEqual(telemetry.working_set(), 102)
            self.assertEqual(dll.call_count, 2)
        self.assertEqual(psapi.GetProcessMemoryInfo.call_count, 2)

    def test_failed_binding_is_retried(self):
        telemetry._memory_api.cache_clear()
        kernel = Mock()
        psapi = Mock()
        psapi.GetProcessMemoryInfo.return_value = False
        with patch.object(telemetry.os, 'name', 'nt'), patch.object(
                telemetry.c, 'WinDLL', side_effect=[OSError('unavailable'), kernel, psapi],
                create=True) as dll:
            self.assertIsNone(telemetry.working_set())
            self.assertIsNone(telemetry.working_set())
            self.assertEqual(dll.call_count, 3)


if __name__ == '__main__':
    unittest.main()
