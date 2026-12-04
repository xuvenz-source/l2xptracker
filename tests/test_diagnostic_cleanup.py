"""Cleanup never touches arbitrary files, current evidence, or changed candidates."""
import os,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import Mock,patch
from diagnostic_cleanup import cleanup_candidates,remove_confirmed
from diagnostic_ui import DiagnosticActions

NOW=datetime(2026,12,4,12,tzinfo=timezone.utc)

class DiagnosticCleanupTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name).resolve()
    def make(self,kind,days,suffix='0123456789ab',modified=None):
        stamp=(NOW-timedelta(days=days)).strftime('%Y%m%dT%H%M%S%fZ')
        path=self.folder/f'{kind}-{stamp}-{suffix}.zip'
        path.write_bytes(b'fixture')
        mtime=(NOW-timedelta(days=days if modified is None else modified)).timestamp()
        os.utime(path,(mtime,mtime))
        return path

    def test_only_old_generated_zip_candidates_and_newest_per_kind_kept(self):
        old=self.make('l2-ocr-evidence',60)
        newest=self.make('l2-ocr-evidence',40)
        bundle=self.make('l2-diagnostic-bundle',90)
        snapshot=self.make('l2-evidence-snapshot',50)
        recent=self.make('l2-evidence-snapshot',4)
        modified=self.make('l2-evidence-snapshot',60,modified=1)
        exact=self.make('l2-evidence-snapshot',30)
        unrelated=[self.folder/name for name in ('l2-resource-diagnostics.json','l2-ocr-evidence.zip','tracker-diagnostics.log','sessions.sqlite3','custom.zip','l2-ocr-evidence-20269999T120000000000Z-0123456789ab.zip')]
        for p in unrelated:p.write_bytes(b'keep')
        nested=self.folder/'subfolder';nested.mkdir()
        folder_with_zip_name=self.folder/'l2-ocr-evidence-20200101T120000000000Z-0123456789ab.zip';folder_with_zip_name.mkdir()
        approved=cleanup_candidates(self.folder,now=NOW)
        self.assertEqual({e.name for e in approved},{old.name,snapshot.name})
        removed,skipped=remove_confirmed(self.folder,approved,now=NOW)
        self.assertEqual(set(removed),{old.name,snapshot.name});self.assertEqual(skipped,())
        for p in [newest,bundle,recent,modified,exact,nested,folder_with_zip_name,*unrelated]:self.assertTrue(p.exists())

    def test_revalidate_changed_and_newest_after_confirmation(self):
        first=self.make('l2-ocr-evidence',80)
        second=self.make('l2-ocr-evidence',70)
        newest=self.make('l2-ocr-evidence',50)
        approved=cleanup_candidates(self.folder,now=NOW)
        self.assertEqual(len(approved),2)
        first.write_bytes(b'replaced after preview')
        newest.unlink()
        removed,skipped=remove_confirmed(self.folder,approved,now=NOW)
        self.assertFalse(removed)
        self.assertEqual(set(skipped),{first.name,second.name})
        self.assertTrue(first.exists());self.assertTrue(second.exists())

    def test_hardlinked_and_symlink_candidates_are_not_removed(self):
        source=self.make('l2-ocr-evidence',90)
        self.make('l2-ocr-evidence',1)
        link=self.folder/'other-copy.zip'
        try:os.link(source,link)
        except OSError:self.skipTest('Hard links unavailable')
        self.assertFalse(cleanup_candidates(self.folder,now=NOW))
        self.assertTrue(source.exists());self.assertTrue(link.exists())
        symlink=self.folder/'l2-ocr-evidence-20200101T120000000000Z-0123456789ab.zip'
        try:symlink.symlink_to(source)
        except OSError:return # Windows may require developer mode.
        self.assertFalse(cleanup_candidates(self.folder,now=NOW))
        self.assertTrue(symlink.is_symlink())

    def test_folder_shortcuts_and_manual_default_use_export_location(self):
        app=DiagnosticActions();app.root=Mock()
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_ui.os.startfile',create=True) as open_folder:
            app.open_diagnostic_folder();app.open_ocr_diagnostics()
            self.assertEqual(open_folder.call_count,2)
            self.assertEqual(open_folder.call_args.args,(self.folder,))
            self.assertEqual(app.diagnostic_initial_dir(),str(self.folder))
        with patch('diagnostic_ui.evidence_directory',side_effect=OSError('read only')):
            self.assertIsNone(app.diagnostic_initial_dir())

    def test_cleanup_requires_confirmation_and_no_pending_export(self):
        old=self.make('l2-ocr-evidence',100);self.make('l2-ocr-evidence',1)
        app=DiagnosticActions();app.root=Mock()
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_cleanup.cleanup_candidates',wraps=lambda folder:cleanup_candidates(folder,now=NOW)),patch('diagnostic_cleanup.remove_confirmed') as remove,patch('diagnostic_ui.messagebox.askyesno',return_value=False) as confirm,patch('diagnostic_ui.messagebox.showinfo'):
            app.clear_outdated_diagnostics()
            confirm.assert_called_once();remove.assert_not_called()
            app.diagnostic_export_busy=True
            app.clear_outdated_diagnostics()
            confirm.assert_called_once()
            remove.assert_not_called()
            self.assertTrue(old.exists())
