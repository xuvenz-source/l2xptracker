"""Folder-lock recovery must not modify either installation before retry."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
import updater
from test_updater import install,NEXT_VERSION
from version import VERSION,APP_NAME,MARKER


def lock_error(code=32):
    error=PermissionError('simulated Windows sharing violation')
    error.winerror=code
    return error


def with_diagnostics(root,version,content=None):
    install(root,version)
    folder=root/'diagnostics';folder.mkdir()
    if content is not None:(folder/'evidence.zip').write_bytes(content)
    (root/MARKER).write_text(json.dumps(updater.install_manifest(root,version)))


class UpdateFolderLockTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        base=Path(temp.name).resolve()
        self.root=base/'current';self.stage=base/'.l2tracker-update-test';self.new=self.stage/APP_NAME
        with_diagnostics(self.root,VERSION,b'evidence')
        with_diagnostics(self.new,NEXT_VERSION)
        channel=patch('updater.BUILD_CHANNEL','stable');channel.start();self.addCleanup(channel.stop)

    def switch(self,launch=lambda root:None):
        return updater.switch_install(self.root,self.stage,NEXT_VERSION,launch=launch,channel='stable')

    def test_transient_sharing_lock_is_retried_automatically(self):
        original=updater.os.replace
        calls=[]
        def rename(source,target):
            calls.append((source,target))
            if len(calls)==1:raise lock_error()
            return original(source,target)
        with patch('updater.os.replace',side_effect=rename),patch('updater.time.sleep'):
            backup=self.switch()
        self.assertEqual(len(calls),3)
        updater.validate_install(self.root,NEXT_VERSION)
        updater.validate_install(backup,VERSION)
        self.assertEqual((self.root/'diagnostics'/'evidence.zip').read_bytes(),b'evidence')

    def test_persistent_lock_leaves_verified_stage_and_previous_install_for_retry(self):
        launch=Mock()
        with patch('updater.os.replace',side_effect=lock_error()),patch('updater.time.monotonic',side_effect=[0,16]):
            with self.assertRaises(updater.InstallationFolderLocked) as error:self.switch(launch)
        self.assertIn('File Explorer',str(error.exception))
        self.assertIn('diagnostics',str(error.exception))
        self.assertIn('Retry installation',str(error.exception))
        launch.assert_not_called()
        updater.validate_install(self.root,VERSION)
        updater.validate_install(self.new,NEXT_VERSION)
        self.assertEqual(list((self.new/'diagnostics').iterdir()),[])
        self.assertEqual(list(self.root.parent.glob('current.backup-*')),[])
        # Evidence added while the lock is resolved is included on retry.
        (self.root/'diagnostics'/'new.json').write_text('new')
        backup=self.switch(launch)
        launch.assert_called_once_with(self.root)
        self.assertEqual((self.root/'diagnostics'/'evidence.zip').read_bytes(),b'evidence')
        self.assertEqual((self.root/'diagnostics'/'new.json').read_text(),'new')
        updater.validate_install(backup,VERSION)

    def test_evidence_copy_error_rolls_back_and_is_not_retryable_lock(self):
        with patch('updater.shutil.copytree',side_effect=lock_error()):
            with self.assertRaisesRegex(RuntimeError,'previous installation restored') as error:self.switch()
        self.assertNotIsInstance(error.exception,updater.InstallationFolderLocked)
        updater.validate_install(self.root,VERSION)
        self.assertEqual((self.root/'diagnostics'/'evidence.zip').read_bytes(),b'evidence')

    def test_second_rename_lock_rolls_back_instead_of_offering_unsafe_retry(self):
        original=updater.rename_install
        def rename(source,target,*args,**kwargs):
            if source==self.new:raise updater.FolderRenameLocked('second rename blocked')
            return original(source,target,*args,**kwargs)
        with patch('updater.rename_install',side_effect=rename):
            with self.assertRaisesRegex(RuntimeError,'previous installation restored') as error:self.switch()
        self.assertNotIsInstance(error.exception,updater.InstallationFolderLocked)
        updater.validate_install(self.root,VERSION)

    def test_unrelated_errors_not_misreported_as_folder_locks(self):
        error=lock_error(87)
        with patch('updater.os.replace',side_effect=error):
            with self.assertRaises(PermissionError):self.switch()
        self.assertEqual(updater.update_failure_detail(error),str(error))
        self.assertIn('diagnostics',updater.update_failure_detail(lock_error()))
        self.assertEqual(updater.update_failure_detail(ValueError('checksum mismatch')),'checksum mismatch')
