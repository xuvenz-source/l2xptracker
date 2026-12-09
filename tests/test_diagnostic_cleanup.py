"""Cleanup never touches arbitrary files, current evidence, or changed candidates."""
import json,os,tempfile,unittest,zipfile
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
        manifest=dict(version='0.63.40',samples=[dict(folder='row-01',text='fixture',passes=[])],context=None)
        created=NOW-timedelta(days=days)
        with zipfile.ZipFile(path,'w') as archive:
            if kind=='l2-diagnostic-bundle':
                manifest['bundle']=dict(kind='full_diagnostic_bundle',created_at=created.isoformat())
                archive.writestr('l2-tahoma-diagnostics.json','{}')
            elif kind=='l2-evidence-snapshot':
                manifest['snapshot']=dict(kind='recent_evidence_snapshot',window_end=created.isoformat())
            archive.writestr('row-01/raw.png',b'fixture')
            archive.writestr('manifest.json',json.dumps(manifest))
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
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_cleanup.cleanup_candidates',wraps=lambda folder:cleanup_candidates(folder,now=NOW)) as scan,patch('diagnostic_cleanup.remove_confirmed') as remove,patch('diagnostic_ui.messagebox.askyesno',return_value=False) as confirm,patch('diagnostic_ui.messagebox.showinfo'),patch('diagnostic_ui.threading.Thread') as thread:
            app.clear_outdated_diagnostics()
            self.assertTrue(app.diagnostic_export_busy)
            scan.assert_not_called();confirm.assert_not_called()
            worker=thread.call_args.kwargs['target'];poll=app.root.after.call_args.args[1]
            app.clear_outdated_diagnostics()
            thread.assert_called_once()
            worker()
            scan.assert_called_once();confirm.assert_not_called()
            self.assertTrue(app.diagnostic_export_busy)
            poll()
            confirm.assert_called_once();remove.assert_not_called()
            self.assertFalse(app.diagnostic_export_busy)
            self.assertTrue(old.exists())

    def test_confirmed_cleanup_revalidates_on_second_worker(self):
        changed=self.make('l2-ocr-evidence',100)
        old=self.make('l2-ocr-evidence',90)
        newest=self.make('l2-ocr-evidence',1)
        app=DiagnosticActions();app.root=Mock()
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_cleanup.cleanup_candidates',wraps=lambda folder,**kwargs:cleanup_candidates(folder,now=NOW)),patch('diagnostic_cleanup.remove_confirmed',wraps=lambda folder,entries:remove_confirmed(folder,entries,now=NOW)) as remove,patch('diagnostic_ui.messagebox.askyesno',return_value=True) as confirm,patch('diagnostic_ui.messagebox.showinfo') as info,patch('diagnostic_ui.threading.Thread') as thread:
            app.clear_outdated_diagnostics()
            thread.call_args.kwargs['target']()
            app.root.after.call_args.args[1]()
            confirm.assert_called_once()
            self.assertEqual(thread.call_count,2)
            self.assertTrue(app.diagnostic_export_busy)
            remove.assert_not_called()
            changed.write_bytes(b'changed after confirmation')
            thread.call_args.kwargs['target']()
            self.assertTrue(app.diagnostic_export_busy)
            info.assert_not_called()
            app.root.after.call_args.args[1]()
            self.assertFalse(app.diagnostic_export_busy)
            self.assertIn('Deleted 1 old',info.call_args.args[1])
            self.assertIn('Kept 1 changed',info.call_args.args[1])
        self.assertTrue(changed.exists());self.assertTrue(newest.exists());self.assertFalse(old.exists())

    def test_cleanup_confirmation_retains_lifecycle_guard(self):
        from tracker import App
        from update_ui import UpdateUI
        old=self.make('l2-ocr-evidence',100);self.make('l2-ocr-evidence',1)
        app=DiagnosticActions();app.root=Mock()
        updater=UpdateUI.__new__(UpdateUI);updater.app=app
        def confirm(*args,**kwargs):
            self.assertTrue(app.diagnostic_export_busy)
            self.assertFalse(updater.idle())
            self.assertFalse(App.close(app))
            app.clear_outdated_diagnostics()
            return False
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_cleanup.cleanup_candidates',wraps=lambda folder:cleanup_candidates(folder,now=NOW)),patch('diagnostic_cleanup.remove_confirmed') as remove,patch('diagnostic_ui.messagebox.askyesno',side_effect=confirm),patch('diagnostic_ui.messagebox.showinfo'),patch('diagnostic_ui.threading.Thread') as thread:
            app.clear_outdated_diagnostics()
            thread.call_args.kwargs['target']()
            app.root.after.call_args.args[1]()
            thread.assert_called_once();remove.assert_not_called()
            self.assertFalse(app.diagnostic_export_busy)
        self.assertTrue(old.exists())

    def test_scan_failure_does_not_confirm_and_releases_guard_on_poll(self):
        app=DiagnosticActions();app.root=Mock()
        with patch('diagnostic_ui.evidence_directory',return_value=self.folder),patch('diagnostic_cleanup.cleanup_candidates',side_effect=OSError('unavailable')),patch('diagnostic_ui.messagebox.askyesno') as confirm,patch('diagnostic_ui.messagebox.showerror') as error,patch('diagnostic_ui.threading.Thread') as thread:
            app.clear_outdated_diagnostics()
            thread.call_args.kwargs['target']()
            error.assert_not_called();confirm.assert_not_called()
            self.assertTrue(app.diagnostic_export_busy)
            app.root.after.call_args.args[1]()
            self.assertFalse(app.diagnostic_export_busy)
            error.assert_called_once();confirm.assert_not_called()

    def test_generated_names_alone_do_not_authorize_deletion(self):
        old=self.make('l2-ocr-evidence',90)
        newest=self.make('l2-ocr-evidence',60)
        corrupt=self.make('l2-ocr-evidence',1)
        corrupt.write_bytes(b'not a ZIP')
        wrong=self.make('l2-evidence-snapshot',90)
        with zipfile.ZipFile(wrong,'w') as archive:
            archive.writestr('unrelated.txt','keep')
        self.make('l2-evidence-snapshot',1)
        for path in (corrupt,wrong):
            mtime=(NOW-timedelta(days=90)).timestamp()
            os.utime(path,(mtime,mtime))
        approved=cleanup_candidates(self.folder,now=NOW)
        self.assertEqual([e.name for e in approved],[old.name])
        removed,skipped=remove_confirmed(self.folder,approved,now=NOW)
        self.assertEqual(removed,(old.name,))
        self.assertEqual(skipped,())
        self.assertTrue(newest.exists())
        self.assertTrue(corrupt.exists())
        self.assertTrue(wrong.exists())

    def test_manifest_bounds_unexpected_members_and_timestamp_mismatch(self):
        from diagnostic_cleanup import inspect_entry,verified_manifest,MANIFEST_LIMIT
        path=self.make('l2-evidence-snapshot',90)
        entry=inspect_entry(path)
        self.assertTrue(verified_manifest(path,entry))
        with zipfile.ZipFile(path,'w') as archive:
            archive.writestr('manifest.json',' '* (MANIFEST_LIMIT+1))
        self.assertFalse(verified_manifest(path,entry))
        path=self.make('l2-evidence-snapshot',90)
        with zipfile.ZipFile(path,'a') as archive:
            archive.writestr('unexpected.txt','keep')
        self.assertFalse(verified_manifest(path,entry))
        path=self.make('l2-evidence-snapshot',90)
        renamed=self.folder/path.name.replace((NOW-timedelta(days=90)).strftime('%Y%m%d'),(NOW-timedelta(days=91)).strftime('%Y%m%d'))
        self.assertNotEqual(path,renamed)
        path.rename(renamed)
        self.assertFalse(verified_manifest(renamed,inspect_entry(renamed)))

    def test_manual_export_can_use_other_directory_when_default_is_unavailable(self):
        from diagnostic_json import write_prepared_report
        app=DiagnosticActions();app.root=Mock()
        chosen=self.folder/'manual.json'
        with patch('diagnostic_ui.evidence_directory',side_effect=OSError('read only')),patch('diagnostic_ui.evidence_directory_path',return_value=self.folder/'unavailable'),patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.messagebox.showinfo'):
            app.start_manual_diagnostic_export('Test','resource_export',write_prepared_report,chosen,{'samples':[]})
            self.assertTrue(app.diagnostic_export_busy)
            thread.call_args.kwargs['target']()
            app.root.after.call_args.args[1]()
            self.assertFalse(app.diagnostic_export_busy)
        self.assertEqual(json.loads(chosen.read_text()),{'samples':[]})

    def test_actual_export_writers_match_cleanup_manifest_rules(self):
        from diagnostic_bundle import export_bundle
        from evidence_snapshot import export_snapshot
        from diagnostic_cleanup import inspect_entry,verified_manifest
        from ocr_evidence import OcrEvidence
        import numpy as np
        evidence=OcrEvidence()
        with patch('ocr_evidence.datetime') as clock:
            clock.now.return_value=NOW
            evidence.record(np.zeros((12,100,3),np.uint8),('item',),[],'uncertain:item','fixture')
            auto=evidence.export_automatic(self.folder,{})
        bundle,_=export_bundle(self.folder,evidence,None,{},dict(performance={}),now=NOW)
        snapshot,_=export_snapshot(self.folder,5,evidence,None,{},now=NOW)
        for path in (auto,bundle,snapshot):
            with self.subTest(path=path.name):
                entry=inspect_entry(path)
                self.assertIsNotNone(entry)
                self.assertTrue(verified_manifest(path,entry))

    def test_large_recent_history_skips_unneeded_zip_reads(self):
        from diagnostic_cleanup import verified_manifest
        old=self.make('l2-evidence-snapshot',60)
        latest=self.make('l2-evidence-snapshot',1)
        invalid=self.make('l2-evidence-snapshot',0)
        invalid.write_bytes(b'not an archive')
        for i in range(100):
            self.make('l2-evidence-snapshot',2+i%20,suffix=f'{i:012x}')
        with patch('diagnostic_cleanup.verified_manifest',wraps=verified_manifest) as verify:
            candidates=cleanup_candidates(self.folder,now=NOW)
            self.assertEqual([e.name for e in candidates],[old.name])
            self.assertEqual([call.args[0] for call in verify.call_args_list],[invalid,latest,old])
        self.assertEqual(len(list(self.folder.iterdir())),103)

    def test_modified_older_archive_remains_newest_protection_candidate(self):
        old=self.make('l2-ocr-evidence',90)
        modified=self.make('l2-ocr-evidence',60,modified=2)
        with patch('diagnostic_cleanup.verified_manifest',wraps=__import__('diagnostic_cleanup').verified_manifest) as verify:
            candidates=cleanup_candidates(self.folder,now=NOW)
            self.assertEqual([e.name for e in candidates],[old.name])
            self.assertEqual([call.args[0] for call in verify.call_args_list],[modified,old])

    def test_corrupt_deflate_manifest_does_not_abort_cleanup_of_other_files(self):
        import struct
        from diagnostic_cleanup import inspect_entry,verified_manifest
        old=self.make('l2-ocr-evidence',90)
        damaged=self.make('l2-ocr-evidence',80)
        latest=self.make('l2-ocr-evidence',1)
        with zipfile.ZipFile(damaged,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('manifest.json',json.dumps(dict(version='0.63.44',samples=[],context=None)))
            info=archive.getinfo('manifest.json')
        raw=bytearray(damaged.read_bytes())
        name_len,extra_len=struct.unpack_from('<HH',raw,info.header_offset+26)
        # Reserved DEFLATE block type: decompression fails before a CRC check.
        raw[info.header_offset+30+name_len+extra_len]=255
        damaged.write_bytes(raw)
        mtime=(NOW-timedelta(days=80)).timestamp();os.utime(damaged,(mtime,mtime))
        self.assertFalse(verified_manifest(damaged,inspect_entry(damaged)))
        approved=cleanup_candidates(self.folder,now=NOW)
        self.assertEqual([e.name for e in approved],[old.name])
        self.assertEqual(remove_confirmed(self.folder,approved,now=NOW),((old.name,),()))
        self.assertTrue(damaged.exists());self.assertTrue(latest.exists())

    def test_unknown_manifest_compression_is_preserved_without_decoding(self):
        from diagnostic_cleanup import inspect_entry,verified_manifest
        path=self.make('l2-ocr-evidence',90)
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_BZIP2) as archive:
            archive.writestr('manifest.json',json.dumps(dict(version='0.63.44',samples=[],context=None)))
        with patch('diagnostic_cleanup.zipfile.ZipFile.open',side_effect=AssertionError('unexpected compression')):
            self.assertFalse(verified_manifest(path,inspect_entry(path)))


    def test_actual_target_and_vital_exports_are_recognized_for_cleanup(self):
        import numpy as np
        from types import SimpleNamespace
        from target_evidence import TargetEvidence
        from diagnostic_bundle import export_bundle
        from evidence_snapshot import export_snapshot
        from diagnostic_cleanup import inspect_entry,verified_manifest
        target=TargetEvidence()
        frame=np.zeros((10,20,3),np.uint8)
        created=NOW-timedelta(days=60)
        with patch('target_evidence.datetime') as clock:
            clock.now.return_value=created
            self.assertTrue(target.record('2026-10-05T12:00:00',frame,dict(left=0,top=0,width=20,height=10)))
        vital=SimpleNamespace(native_observation_history=lambda predicate:{
            'history':{'hp':[{'recorded_at':created.isoformat()}]},
            'missing_fill_history':{'mp':[{'recorded_at':created.isoformat()}]}})
        bundle,_=export_bundle(self.folder,None,None,{},dict(performance={}),now=created,target_evidence=target)
        recent,_=export_snapshot(self.folder,5,None,None,{},now=created,vital=vital,target_evidence=target)
        vital_only,_=export_snapshot(self.folder,5,None,None,{},now=created,vital=vital)
        for path in (bundle,recent,vital_only):
            self.assertTrue(verified_manifest(path,inspect_entry(path)),path.name)
            os.utime(path,(created.timestamp(),created.timestamp()))
        self.make('l2-diagnostic-bundle',1)
        self.make('l2-evidence-snapshot',1)
        candidates=cleanup_candidates(self.folder,now=NOW)
        self.assertEqual({e.name for e in candidates},{bundle.name,recent.name,vital_only.name})
        # Preview only: no real cleanup is performed by this test.

    def test_component_declarations_fail_closed_for_missing_or_unexpected_members(self):
        from diagnostic_cleanup import inspect_entry,verified_manifest
        for kind in ('l2-diagnostic-bundle','l2-evidence-snapshot'):
            path=self.make(kind,60)
            entry=inspect_entry(path)
            with zipfile.ZipFile(path) as archive:
                members={n:archive.read(n) for n in archive.namelist()}
            manifest=json.loads(members['manifest.json'])
            scope=manifest['bundle' if kind=='l2-diagnostic-bundle' else 'snapshot']
            scope['counts']={'target_samples':1}
            if kind=='l2-diagnostic-bundle':scope['components']={'target_evidence':'target-evidence.zip'}
            members['manifest.json']=json.dumps(manifest)
            with zipfile.ZipFile(path,'w') as archive:
                for n,data in members.items():archive.writestr(n,data)
            self.assertFalse(verified_manifest(path,entry))
            with zipfile.ZipFile(path,'a') as archive:archive.writestr('target-evidence.zip',b'not a nested ZIP')
            self.assertFalse(verified_manifest(path,entry))
            scope['counts']['target_samples']=0
            members['manifest.json']=json.dumps(manifest)
            members['target-evidence.zip']=b'unexpected'
            with zipfile.ZipFile(path,'w') as archive:
                for n,data in members.items():archive.writestr(n,data)
            self.assertFalse(verified_manifest(path,entry))


    def test_oversized_and_duplicate_key_archives_never_become_cleanup_candidates(self):
        from diagnostic_cleanup import inspect_entry,verified_manifest,ARCHIVE_LIMIT
        path=self.make('l2-diagnostic-bundle',60)
        with path.open('wb') as out:out.truncate(ARCHIVE_LIMIT+1)
        with patch('diagnostic_cleanup.zipfile.ZipFile') as open_zip:
            self.assertFalse(verified_manifest(path,inspect_entry(path)))
            open_zip.assert_not_called()
        path=self.make('l2-evidence-snapshot',60)
        with zipfile.ZipFile(path) as archive:
            members={n:archive.read(n) for n in archive.namelist()}
        raw=members['manifest.json'].decode()
        members['manifest.json']=raw.replace('"samples":','"samples":[],"samples":',1)
        with zipfile.ZipFile(path,'w') as archive:
            for n,data in members.items():archive.writestr(n,data)
        self.assertFalse(verified_manifest(path,inspect_entry(path)))
