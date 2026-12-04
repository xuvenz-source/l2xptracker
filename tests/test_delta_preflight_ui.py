"""Delta preflight and download offer regressions."""
import json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch,Mock
import test_experimental_delta as fixtures
from test_experimental_delta import BASE,TARGET
from delta import reconstruct,MANIFEST
from version import APP_NAME
from updater_view import download_offer
from startup_update import StartupUpdater
from update_ui import UpdateUI

class DeltaPreflightTests(unittest.TestCase):
    def changed_manifest(self,archive,out,change):
        with zipfile.ZipFile(archive) as source,zipfile.ZipFile(out,'w') as dest:
            for entry in source.infolist():
                data=source.read(entry)
                if entry.filename==APP_NAME+'/'+MANIFEST:
                    manifest=json.loads(data);change(manifest);data=json.dumps(manifest).encode()
                dest.writestr(entry,data)

    def test_reject_late_invalid_metadata_before_local_copy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            old,new,archive,_=fixtures.ExperimentalDeltaTests().packages(p)
            bad=p/'bad.zip'
            def corrupt(m):m['files']['ocr/same.dat']['sha256']='x'*64
            self.changed_manifest(archive,bad,corrupt)
            with patch('delta.shutil.copyfile',side_effect=AssertionError('copied before preflight')):
                with self.assertRaisesRegex(ValueError,'metadata'):
                    reconstruct(bad,old,p/'stage',BASE,TARGET)

    def test_reject_total_size_before_local_copy(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            old,new,archive,_=fixtures.ExperimentalDeltaTests().packages(p)
            bad=p/'bad.zip'
            def corrupt(m):m['files']['ocr/same.dat']['size']=2**31
            self.changed_manifest(archive,bad,corrupt)
            with patch('delta.shutil.copyfile',side_effect=AssertionError('copied before preflight')):
                with self.assertRaisesRegex(ValueError,'size limit'):
                    reconstruct(bad,old,p/'stage',BASE,TARGET)

    def test_downloaded_changed_file_must_match_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d).resolve()
            old,new,archive,_=fixtures.ExperimentalDeltaTests().packages(p)
            bad=p/'bad.zip'
            def corrupt(m):m['files'][m['changed'][0]]['sha256']='0'*64
            self.changed_manifest(archive,bad,corrupt)
            with patch('delta.shutil.copyfile',side_effect=AssertionError('copied before verification')):
                with self.assertRaisesRegex(ValueError,'verification'):
                    reconstruct(bad,old,p/'stage',BASE,TARGET)

class DownloadOfferTests(unittest.TestCase):
    def test_size_summary_respects_channel_switch_and_unknown_size(self):
        info=dict(size=80*1024**2,delta=dict(size=16*1024**2))
        self.assertIn('Incremental download: 16.0 MiB',download_offer(info))
        self.assertIn('full package: 80.0 MiB',download_offer(info))
        self.assertIn('verification fails',download_offer(info))
        self.assertEqual(download_offer(dict(info,switching=True)),'Full download: 80.0 MiB.')
        self.assertEqual(download_offer(dict(info,delta=dict(size=info['size']))),'Full download: 80.0 MiB.')
        self.assertIn('unavailable',download_offer({}))

    def test_startup_manual_offer_displays_estimate(self):
        u=StartupUpdater.__new__(StartupUpdater);u.view=Mock()
        info=dict(version=TARGET,channel='experimental',size=80*1024**2,delta=dict(size=16*1024**2))
        with patch('startup_update.load_auto_update',return_value=False):u.offer(info)
        self.assertEqual(u.state,'offer')
        u.view.detail.set.assert_called_once_with(download_offer(info))

    def test_dashboard_manual_offer_displays_estimate(self):
        u=UpdateUI.__new__(UpdateUI);u.app=Mock();u.idle=Mock(return_value=True);u.begin_install=Mock();u.checking=False
        u.available=dict(version=TARGET,notes='',channel='experimental',size=80*1024**2,delta=dict(size=16*1024**2))
        with patch('update_ui.messagebox.askyesno',return_value=True) as ask,patch('update_ui.load_update_channel',return_value='experimental'):u.manual_offer()
        self.assertIn(download_offer(u.available),ask.call_args.args[1])
        u.begin_install.assert_called_once_with(u.available)
