import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

from freeze_capture_smoke import clean_environment, inventory, run_frozen
from run_capture_smoke import CHECKS, TIMEOUT


class FrozenCaptureSmokeTests(unittest.TestCase):
    def test_clean_path_and_environment(self):
        original = {'WINDIR': r'C:\Windows', 'PATH': 'venv', 'PYTHONPATH': 'source',
                    'pythonhome': 'interpreter', 'VIRTUAL_ENV': 'venv', 'TEMP': 'temp'}
        clean = clean_environment(original)
        self.assertNotIn('PYTHONPATH', clean)
        self.assertNotIn('pythonhome', clean)
        self.assertNotIn('VIRTUAL_ENV', clean)
        self.assertNotIn('venv', clean['PATH'])
        self.assertEqual(clean['TEMP'], 'temp')
        self.assertEqual(original['PATH'], 'venv')

    def test_exact_frozen_report_and_isolated_invocation(self):
        raw = json.dumps(dict(passed=True, **dict.fromkeys(CHECKS, True))).encode()
        runner = Mock(return_value=subprocess.CompletedProcess([], 0, raw, b'private'))
        result = run_frozen(Path('probe.exe'), Path('isolated'), runner=runner,
                            env={'WINDIR': 'Windows'})
        self.assertTrue(result['passed'])
        self.assertEqual(runner.call_args.args[0], ['probe.exe'])
        self.assertEqual(runner.call_args.kwargs['cwd'], Path('isolated'))
        self.assertEqual(runner.call_args.kwargs['timeout'], TIMEOUT)
        self.assertNotIn('private', str(result))

    def test_frozen_failure_and_timeout(self):
        for exception, status in [(OSError('private'), 'start_failed'),
                                  (subprocess.TimeoutExpired('probe', TIMEOUT), 'timeout')]:
            result = run_frozen('probe.exe', '.', runner=Mock(side_effect=exception),
                                env={'WINDIR': 'Windows'})
            self.assertEqual(result, dict(passed=False, status=status, checks={}))
        runner = Mock(return_value=subprocess.CompletedProcess([], 3, b'private', b'private'))
        self.assertEqual(run_frozen('probe.exe', '.', runner=runner,
                                   env={'WINDIR': 'Windows'})['status'], 'process_failed')

    def test_inventory_counts_payload_not_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'internal').mkdir()
            (root / 'probe.exe').write_bytes(b'abc')
            (root / 'internal' / 'native.PYD').write_bytes(b'12345')
            (root / 'internal' / 'runtime.dll').write_bytes(b'12')
            self.assertEqual(inventory(root), dict(files=3, bytes=10, native_bytes=7))


if __name__ == '__main__':
    unittest.main()
