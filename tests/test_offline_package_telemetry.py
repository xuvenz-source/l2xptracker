import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, call
from types import SimpleNamespace
from hud import Hud
from hud_pair import load_position
import preferences
from ocr_evidence import png
from PIL import Image
from io import BytesIO
from history import Archive
from performance_stats import PerformanceStats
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

    def test_duplicate_payload_audit_does_not_confuse_names_or_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'portable.zip'
            with ZipFile(path,'w',ZIP_DEFLATED) as archive:
                for name,data in [('ocr/a.dll',b'a'*8192),('_internal/b.dll',b'a'*8192),
                                  ('_internal/c.dll',b'b'*8192),('ocr/tiny',b'x'),('_internal/tiny',b'x')]:
                    archive.writestr('Tracker/'+name,data)
            audit=package_inventory(path)['duplicates']
            self.assertEqual(len(audit['groups']),1)
            self.assertEqual(audit['groups'][0]['paths'],['_internal/b.dll','ocr/a.dll'])
            self.assertEqual(audit['repeated_installed_bytes'],8192)
            self.assertGreater(audit['repeated_compressed_bytes'],0)
            self.assertEqual(audit['minimum_bytes'],4096)
            self.assertIn('not safe removal',audit['note'])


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


class HudKeyPollingTests(unittest.TestCase):
    def panel(self, placement):
        panel = Mock()
        panel.hwnd = 10
        panel.placement = placement
        panel.drag = None
        panel.key_down.return_value = False
        panel.cached_position.return_value = None
        panel.placement_position.return_value = None
        panel.cursor.return_value = (1, 2)
        panel.dimensions.return_value = (100, 100)
        panel.protected.return_value = ()
        panel.standalone_globe = False
        panel.preferred = None
        return panel

    def run_update(self, panel):
        api = Mock()
        api.usable.return_value = True
        api.pid.return_value = 20
        api.foreground.return_value = 30
        api.geometry.return_value = (0, 0, 800, 600)
        target = SimpleNamespace(hwnd=30, pid=20, width=800, height=600)
        frame = Mock()
        with patch('hud.hud_position', return_value=None):
            Hud.update(panel, api, target, None, True, 0, 0, 0, frame=frame)
        panel.hide.assert_called_once()

    def test_normal_poll_checks_mouse_but_not_shift(self):
        panel = self.panel(None)
        self.run_update(panel)
        self.assertEqual(panel.key_down.call_args_list, [call(0x01)])

    def test_armed_placement_checks_shift(self):
        panel = self.panel({'seen': False})
        self.run_update(panel)
        self.assertEqual(panel.key_down.call_args_list, [call(0x01), call(0x10)])
        panel.placement_position.assert_called_once()


class StartupPositionTests(unittest.TestCase):
    def test_one_read_preserves_validation_and_missing_defaults(self):
        with patch('hud_pair.read_preferences', return_value={
                'loot': [10, 20], 'main': [True, 0], 'hp': [-1, 2],
                'mp': [0, 0]}) as read:
            snapshot = read()
            self.assertEqual({key: load_position(key, snapshot=snapshot)
                              for key in ('loot', 'main', 'hp', 'mp', 'vitals')},
                {'loot': (10, 20), 'main': None, 'hp': None,
                 'mp': (0, 0), 'vitals': None})
            read.assert_called_once_with()


class CheckpointTimingTests(unittest.TestCase):
    def test_checkpoint_measures_both_phases_without_changing_payload(self):
        stats = PerformanceStats()
        with tempfile.TemporaryDirectory() as directory:
            archive = Archive(Path(directory) / 'sessions.sqlite3')
            payload = {'events': [[1, 'xp', 'You', 'XP / SP', 100, 10, 'raw']]}
            with patch('history.performance', stats):
                archive.save('session', 'Session', payload)
                with self.assertRaises(TypeError):
                    archive.save('session', 'Session', {'invalid': object()})
            self.assertEqual(archive.records()['session']['data'], payload)
        operations = stats.report()['operations']
        self.assertEqual(operations['checkpoint_encode']['calls'], 2)
        self.assertEqual(operations['checkpoint_encode']['errors'], 1)
        self.assertEqual(operations['checkpoint_commit']['calls'], 1)
        self.assertEqual(operations['checkpoint_commit']['errors'], 0)


class SharedStartupPreferencesTests(unittest.TestCase):
    def test_snapshot_reuses_validation_without_disk_reads(self):
        values = {'pause_on_blur': True, 'auto_update': 1,
                  'hud_opacity': 999, 'hud_net_adena': 'true',
                  'hp_globe_position': [12, 34]}
        with patch('preferences.read_preferences', side_effect=AssertionError('extra read')), patch(
                'hud_pair.read_preferences', side_effect=AssertionError('extra read')):
            self.assertTrue(preferences.load_focus_pause(snapshot=values))
            self.assertTrue(preferences.load_auto_update(snapshot=values))
            self.assertEqual(preferences.load_hud_opacity(snapshot=values), preferences.HUD_OPACITY_DEFAULT)
            self.assertFalse(preferences.load_hud_net_adena(snapshot=values))
            self.assertFalse(preferences.read_bool('resource_monitor_opt_in', False, snapshot=values))
            self.assertEqual(load_position('hp_globe_position', snapshot=values),
                             (12, 34))
            self.assertFalse(preferences.load_focus_pause(snapshot={}))

    def test_live_read_still_uses_disk(self):
        with patch('preferences.read_preferences', return_value={'pause_on_blur': True}) as read:
            self.assertTrue(preferences.load_focus_pause())
            read.assert_called_once_with(None)


class EvidenceCompressionTests(unittest.TestCase):
    def test_exact_pixels_for_both_compression_settings(self):
        for mode, data in [('L', bytes(range(256))), ('RGB', bytes(range(256))*3)]:
            original = Image.frombytes(mode, (16, 16), data)
            for level in (3, 6):
                with Image.open(BytesIO(png(original, compress_level=level))) as restored:
                    self.assertEqual(restored.mode, mode)
                    self.assertEqual(restored.size, original.size)
                    self.assertEqual(restored.tobytes(), data)


if __name__ == '__main__':
    unittest.main()
