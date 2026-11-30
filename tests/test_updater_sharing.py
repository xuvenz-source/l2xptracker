import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from updater import rename_install,switch_install,validate_install
from test_updater import install,NEXT_VERSION
from version import VERSION,APP_NAME


def locked(code=5):
    error=PermissionError('simulated Windows directory lock')
    error.winerror=code
    return error


class SharingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent=Path(self.tmp.name).resolve()
        self.root=self.parent/'current'
        self.stage=self.parent/'.l2tracker-update-test'
        self.new=self.stage/APP_NAME
        install(self.root,VERSION)
        install(self.new,NEXT_VERSION)

    @patch('updater.BUILD_CHANNEL','stable')
    def test_transient_lock_retries_then_installs(self):
        real=os.replace
        calls=[]
        def replace(src,dst):
            calls.append((src,dst))
            if len(calls)<=2:raise locked(32 if len(calls)==1 else 5)
            return real(src,dst)
        with patch('updater.os.replace',side_effect=replace),patch('updater.time.sleep') as sleep:
            backup=switch_install(self.root,self.stage,NEXT_VERSION,launch=lambda r:None,channel='stable')
        self.assertEqual(sleep.call_count,2)
        self.assertEqual(len(calls),4)
        validate_install(self.root,NEXT_VERSION)
        validate_install(backup,VERSION)

    @patch('updater.BUILD_CHANNEL','stable')
    def test_persistent_lock_leaves_original_and_stage(self):
        with patch('updater.os.replace',side_effect=locked()),patch('updater.time.monotonic',side_effect=[0,5,15]),patch('updater.time.sleep'):
            with self.assertRaisesRegex(RuntimeError,'File Explorer'):
                switch_install(self.root,self.stage,NEXT_VERSION,launch=lambda r:None,channel='stable')
        validate_install(self.root,VERSION)
        validate_install(self.new,NEXT_VERSION)
        self.assertEqual(list(self.parent.glob('current.backup-*')),[])

    @patch('updater.BUILD_CHANNEL','stable')
    def test_rollback_rename_retries(self):
        real=os.replace
        calls=[]
        def replace(src,dst):
            calls.append((src,dst))
            if len(calls)==4:raise locked(33)
            return real(src,dst)
        def fail(root):raise RuntimeError('simulated startup failure')
        with patch('updater.os.replace',side_effect=replace),patch('updater.time.sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError,'previous installation restored'):
                switch_install(self.root,self.stage,NEXT_VERSION,launch=fail,channel='stable')
        sleep.assert_called_once()
        validate_install(self.root,VERSION)

    def test_non_sharing_error_is_not_retried(self):
        with patch('updater.os.replace',side_effect=OSError('disk error')) as replace,patch('updater.time.sleep') as sleep:
            with self.assertRaises(OSError):rename_install(self.root,self.parent/'backup')
        replace.assert_called_once()
        sleep.assert_not_called()

    def test_existing_destination_is_not_retried(self):
        with patch('updater.os.replace',side_effect=locked()) as replace,patch('updater.time.sleep') as sleep:
            with self.assertRaises(PermissionError):rename_install(self.root,self.new)
        replace.assert_called_once()
        sleep.assert_not_called()

    @patch('updater.BUILD_CHANNEL','stable')
    def test_activation_rename_failure_restores_original_without_launch(self):
        from unittest.mock import Mock
        real=os.replace
        calls=[]
        def replace(src,dst):
            calls.append((src,dst))
            if src==self.new and dst==self.root:
                raise OSError('simulated activation failure')
            return real(src,dst)
        launch=Mock()
        with patch('updater.os.replace',side_effect=replace):
            with self.assertRaisesRegex(RuntimeError,'previous installation restored'):
                switch_install(self.root,self.stage,NEXT_VERSION,launch=launch,channel='stable')
        launch.assert_not_called()
        self.assertEqual(len(calls),3)
        validate_install(self.root,VERSION)
        validate_install(self.new,NEXT_VERSION)
        self.assertEqual(list(self.parent.glob('current.backup-*')),[])

