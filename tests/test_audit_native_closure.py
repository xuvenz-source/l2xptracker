import hashlib
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from audit_native_closure import inspect_distribution, inspect_closure


class NativeClosureTests(unittest.TestCase):
    def fixture(self, root, *, extra=None, notices=True, version='1.0'):
        path=Path(root)/'demo.whl'
        with ZipFile(path,'w') as z:
            z.writestr('demo-1.0.dist-info/METADATA',
                       'Name: demo\nVersion: '+version+'\nLicense-Expression: MIT\n')
            z.writestr('demo-1.0.dist-info/WHEEL','Tag: cp312-cp312-win_amd64\n')
            z.writestr('demo/module.pyd',b'not executed')
            if notices:z.writestr('demo-1.0.dist-info/licenses/LICENSE',b'test notice')
            if extra:z.writestr(extra,b'unsafe')
        return path,('demo','1.0','cp312-cp312-win_amd64',
                     hashlib.sha256(path.read_bytes()).hexdigest())

    def test_exact_inventory(self):
        with tempfile.TemporaryDirectory() as root:
            path,spec=self.fixture(root)
            report=inspect_distribution(path,spec)
            self.assertEqual(report['license_expression'],'MIT')
            self.assertEqual(report['native_members'],[dict(path='demo/module.pyd',bytes=12)])
            self.assertEqual(report['notices'][0]['sha256'],hashlib.sha256(b'test notice').hexdigest())

    def test_hash_mismatch_and_wrong_version(self):
        with tempfile.TemporaryDirectory() as root:
            path,spec=self.fixture(root)
            with self.assertRaises(ValueError):inspect_distribution(path,(*spec[:3],'0'*64))
            path,spec=self.fixture(root,version='2.0')
            with self.assertRaises(ValueError):inspect_distribution(path,spec)

    def test_missing_notice_and_traversal(self):
        with tempfile.TemporaryDirectory() as root:
            for kwargs in (dict(notices=False),dict(extra='../bad.dll'),
                           dict(extra='DEMO/MODULE.PYD')):
                path,spec=self.fixture(root,**kwargs)
                with self.assertRaises(ValueError):inspect_distribution(path,spec)

    def test_missing_closure(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):inspect_closure(root)


if __name__=='__main__':unittest.main()
