import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile
from audit_window_capture_wheel import inspect_wheel,NAME,DIST


WRAPPER='''class WindowsCapture:
    def __init__(self,window_hwnd=None,cursor_capture=True):pass
    def event(self,handler):pass
    def start_free_threaded(self):pass
class CaptureControl:
    def is_finished(self):pass
    def stop(self):pass
class InternalCaptureControl:
    def stop(self):pass
class Frame:
    def __init__(self,frame_buffer,width,height,timespan):pass
'''


class WheelAuditTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/NAME

    def write(self,*,wrapper=WRAPPER,extra=None):
        with zipfile.ZipFile(self.path,'w') as z:
            z.writestr(DIST+'METADATA','Name: windows-capture\nVersion: 2.0.1\nRequires-Dist: numpy\nRequires-Dist: opencv-python\nLicense: MIT\n')
            z.writestr(DIST+'WHEEL','Tag: cp39-abi3-win_amd64\n')
            z.writestr(DIST+'licenses/LICENSE','MIT')
            z.writestr('windows_capture/__init__.py',wrapper)
            z.writestr('windows_capture/windows_capture.pyd',b'fake binary')
            if extra:
                # ZipInfo normalizes os.sep on Windows. Preserve the actual
                # malicious archive name so the fixture tests the same bytes.
                info=zipfile.ZipInfo('placeholder')
                info.filename=extra
                z.writestr(info,b'unsafe')
        return hashlib.sha256(self.path.read_bytes()).hexdigest()

    def test_static_metadata_and_api_report_without_execution(self):
        digest=self.write(wrapper=WRAPPER+'raise RuntimeError("never execute wrapper")\n')
        with patch('audit_window_capture_wheel.SHA256',digest):
            result=inspect_wheel(self.path)
        self.assertEqual(result['wrapper_api'],'matched')
        self.assertEqual(result['requires_dist'],['numpy','opencv-python'])
        self.assertEqual(result['sha256'],digest)
        self.assertEqual(result['notices'],[DIST+'licenses/LICENSE'])

    def test_untrusted_hash_is_rejected_before_zip_inspection(self):
        self.write()
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            inspect_wheel(self.path)

    def test_traversal_and_unexpected_package_members_rejected(self):
        for name in ('windows_capture/../evil.py','outside.pth','windows_capture/evil\\path'):
            with self.subTest(name=name):
                digest=self.write(extra=name)
                with zipfile.ZipFile(self.path) as archive:
                    self.assertIn(name,[i.orig_filename for i in archive.infolist()])
                with patch('audit_window_capture_wheel.SHA256',digest):
                    with self.assertRaises(ValueError):inspect_wheel(self.path)

    def test_windows_case_collision_and_noncanonical_path_rejected(self):
        for name in ('windows_capture/__INIT__.py','windows_capture/./extra.py',
                     'windows_capture//extra.py'):
            with self.subTest(name=name):
                digest=self.write(extra=name)
                with patch('audit_window_capture_wheel.SHA256',digest):
                    with self.assertRaises(ValueError):inspect_wheel(self.path)

    def test_handle_binding_and_frame_timestamp_contract_required(self):
        for wrapper in (WRAPPER.replace('window_hwnd','window_name'),
                        WRAPPER.replace('timespan','unknown')):
            digest=self.write(wrapper=wrapper)
            with patch('audit_window_capture_wheel.SHA256',digest):
                with self.assertRaisesRegex(ValueError,'API mismatch'):inspect_wheel(self.path)


if __name__=='__main__':unittest.main()
