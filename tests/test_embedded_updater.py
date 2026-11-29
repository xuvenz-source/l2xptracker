import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from updater import (updater_payload,validate_install,install_manifest,launch_helper,
                     switch_install,register_stage,abandon_stage,prune_abandoned_stages)
from version import VERSION,APP_NAME,HELPER_NAME,MARKER
from test_updater import install,NEXT_VERSION


def embed(root,version,bridge=False):
    payload=root/'_internal'/'updater'/HELPER_NAME
    payload.parent.mkdir()
    payload.write_bytes(b'embedded payload')
    if not bridge:(root/HELPER_NAME).unlink()
    (root/MARKER).write_text(json.dumps(install_manifest(root,version)),encoding='utf-8')
    return payload


class EmbeddedUpdaterTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent=Path(self.tmp.name).resolve()
        self.root=self.parent/'current'
        self.stage=self.parent/'.l2tracker-update-abcdefgh'
        self.new=self.stage/APP_NAME
        install(self.root,VERSION)
        install(self.new,NEXT_VERSION)

    def test_legacy_bridge_and_embedded_only_validation(self):
        self.assertEqual(updater_payload(self.root),self.root/HELPER_NAME)
        payload=embed(self.root,VERSION,bridge=True)
        validate_install(self.root,VERSION)
        self.assertEqual(updater_payload(self.root),payload)
        (self.root/HELPER_NAME).unlink()
        (self.root/MARKER).write_text(json.dumps(install_manifest(self.root,VERSION)))
        validate_install(self.root,VERSION)
        payload.unlink()
        with self.assertRaisesRegex(ValueError,'helper missing'):validate_install(self.root,VERSION)

    def test_launch_extracts_embedded_helper_outside_installation(self):
        payload=embed(self.root,VERSION,bridge=True)
        work=self.parent/'helper-work'
        work.mkdir()
        with patch('updater.tempfile.mkdtemp',return_value=str(work)),patch('updater.subprocess.Popen') as popen:
            launch_helper(self.root,self.stage,NEXT_VERSION)
        self.assertEqual((work/HELPER_NAME).read_bytes(),payload.read_bytes())
        self.assertEqual(popen.call_args.args[0][0],str(work/HELPER_NAME))
        self.assertEqual(popen.call_args.kwargs['cwd'],work)

    def test_failed_helper_launch_cleans_extraction(self):
        work=self.parent/'helper-work'
        work.mkdir()
        with patch('updater.tempfile.mkdtemp',return_value=str(work)),patch('updater.subprocess.Popen',side_effect=OSError('failed')):
            with self.assertRaises(OSError):launch_helper(self.root,self.stage,NEXT_VERSION)
        self.assertFalse(work.exists())

    @patch('updater.BUILD_CHANNEL','stable')
    def test_bridge_to_embedded_only_preserves_diagnostics_and_rollback(self):
        embed(self.root,VERSION,bridge=True)
        embed(self.new,NEXT_VERSION)
        for root,version in ((self.root,VERSION),(self.new,NEXT_VERSION)):
            (root/'diagnostics').mkdir()
            (root/MARKER).write_text(json.dumps(install_manifest(root,version)))
        (self.root/'diagnostics'/'evidence.zip').write_bytes(b'private')
        backup=switch_install(self.root,self.stage,NEXT_VERSION,launch=lambda root:None,channel='stable')
        validate_install(self.root,NEXT_VERSION)
        validate_install(backup,VERSION)
        self.assertFalse((self.root/HELPER_NAME).exists())
        self.assertTrue((backup/HELPER_NAME).is_file())
        self.assertEqual((self.root/'diagnostics'/'evidence.zip').read_bytes(),b'private')


class AbandonedStageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent=Path(self.tmp.name).resolve()
        self.root=self.parent/'current'
        install(self.root,VERSION)
    def stage(self,suffix,owner=None,abandoned=False):
        path=self.parent/('.l2tracker-update-'+suffix)
        path.mkdir()
        if owner:
            register_stage(owner,path)
            if abandoned:abandon_stage(owner,path)
        (path/'fixture.txt').write_text('sample')
        return path

    def test_only_owned_abandoned_stages_removed(self):
        failed=self.stage('aaaaaaaa',self.root,True)
        active=self.stage('bbbbbbbb',self.root)
        legacy=self.stage('cccccccc')
        other=self.stage('dddddddd',self.parent/'different',True)
        protected=self.stage('eeeeeeee',self.root,True)
        removed,warnings=prune_abandoned_stages(self.root,VERSION,protect=protected)
        self.assertEqual(removed,[failed])
        self.assertEqual(warnings,[])
        self.assertFalse(failed.exists())
        for path in (active,legacy,other,protected):self.assertTrue(path.exists())

    def test_invalid_live_install_prevents_cleanup(self):
        failed=self.stage('aaaaaaaa',self.root,True)
        (self.root/MARKER).unlink()
        removed,warnings=prune_abandoned_stages(self.root,VERSION)
        self.assertEqual(removed,[])
        self.assertTrue(warnings)
        self.assertTrue(failed.exists())
