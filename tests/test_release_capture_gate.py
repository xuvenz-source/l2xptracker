import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from release_capture_gate import (validate_capture_package,NATIVE,NOTICE,REPORT,SMOKE,CHECKS)


class ReleaseCaptureGateTests(unittest.TestCase):
    def archive(self,folder,*,extra=None,missing=None,passed=True,version='0.63.62'):
        path=Path(folder)/'test.zip'
        rows={NATIVE:b'x'*534016,NOTICE:b'notice',
              REPORT:json.dumps(dict(passed=passed,status='passed',checks=dict.fromkeys(CHECKS,True))),
              SMOKE:json.dumps(dict(ok=True,app_version=version,channel='experimental'))}
        if missing:del rows[missing]
        if extra:rows[extra]=b'x'
        with ZipFile(path,'w') as z:
            for name,value in rows.items():z.writestr(name,value)
        return path

    def test_enabled_archive_requires_native_smoke_and_notice(self):
        import hashlib
        with tempfile.TemporaryDirectory() as folder,patch(
                'release_capture_gate.MIT_SHA256',hashlib.sha256(b'notice').hexdigest()):
            validate_capture_package(self.archive(folder),'0.63.62',required=True)
            for kwargs in (dict(missing=NATIVE),dict(missing=NOTICE),dict(passed=False),
                           dict(version='0.63.61'),dict(extra='app/cv2/cv2.pyd')):
                with self.assertRaises((ValueError,KeyError)):
                    validate_capture_package(self.archive(folder,**kwargs),'0.63.62',required=True)

    def test_disabled_archive_rejects_native_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                validate_capture_package(self.archive(folder),'0.63.62',required=False)
            path=Path(folder)/'desktop.zip'
            with ZipFile(path,'w') as z:z.writestr(SMOKE,'{}')
            validate_capture_package(path,'0.63.62',required=False)


if __name__=='__main__':unittest.main()
