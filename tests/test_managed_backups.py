import tempfile
import os
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from history import Archive
from instance_lock import InstanceLease
from managed_backups import daily_backup, managed_files
from test_v016 import data
from update_ui import UpdateUI
from diagnostic_ui import DiagnosticActions


class ManagedBackupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.archive=Archive(self.root/'sessions.sqlite3')
        self.archive.save('a','A',data(100,20,30))
        self.directory=self.root/'session-backups'

    def rename_day(self,path,day):
        return path.rename(path.with_name('sessions-'+day+path.name[17:]))

    def test_daily_snapshot_and_no_duplicate(self):
        snapshot=daily_backup(self.archive.path,self.directory)
        self.assertTrue(snapshot.is_file())
        self.assertTrue(Archive(snapshot).inspect()['ok'])
        self.assertIsNone(daily_backup(self.archive.path,self.directory))
        self.assertEqual(managed_files(self.directory),[snapshot])
        self.archive.save('a','A',data(100,40,30))
        self.assertEqual(Archive(snapshot).summary('a')['totals']['You','XP / SP'],20)

    def test_retention_preserves_manual_and_damaged_copies(self):
        first=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        second=self.rename_day(daily_backup(self.archive.path,self.directory),'20000102')
        damaged=self.directory/('sessions-99991231T000000000000Z-'+'a'*32+'.sqlite3')
        damaged.write_bytes(b'damaged')
        manual=self.directory/'my-manual-backup.sqlite3'
        manual.write_bytes(b'manual')
        latest=daily_backup(self.archive.path,self.directory,keep=2)
        self.assertFalse(first.exists())
        for path in (second,latest,damaged,manual):self.assertTrue(path.exists())
        self.assertEqual(damaged.read_bytes(),b'damaged')
        self.assertEqual(manual.read_bytes(),b'manual')

    def test_invalid_new_snapshot_never_prunes_existing_copy(self):
        good=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        before=good.read_bytes()
        self.archive.save('a','A',{})
        with self.assertRaisesRegex(ValueError,'failed validation'):
            daily_backup(self.archive.path,self.directory,keep=1)
        self.assertEqual(managed_files(self.directory),[good])
        self.assertEqual(good.read_bytes(),before)
        self.assertFalse(any(self.directory.glob('.stage-*')))

    def test_failed_publication_leaves_old_backup(self):
        good=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        with patch('managed_backups.os.replace',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                daily_backup(self.archive.path,self.directory,keep=1)
        self.assertEqual(managed_files(self.directory),[good])
        self.assertFalse(any(self.directory.glob('.stage-*')))

    def test_contended_maintenance_lease(self):
        self.directory.mkdir()
        lease=InstanceLease(self.directory/'managed.sqlite3')
        self.assertTrue(lease.acquire())
        try:self.assertIsNone(daily_backup(self.archive.path,self.directory))
        finally:lease.release()
        self.assertEqual(managed_files(self.directory),[])
        self.assertIsNotNone(daily_backup(self.archive.path,self.directory))

    def test_retention_excludes_hardlinked_backup(self):
        old=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        external=self.root/'external.sqlite3'
        try:os.link(old,external)
        except OSError:self.skipTest('Hard links unavailable')
        latest=daily_backup(self.archive.path,self.directory,keep=1)
        self.assertTrue(old.exists());self.assertTrue(external.exists())
        self.assertEqual(managed_files(self.directory),[latest])

    def test_changed_backup_after_health_check_is_not_pruned(self):
        from managed_backups import healthy
        old=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        def changed(path):
            valid=healthy(path)
            if path==old:path.write_bytes(b'externally replaced after inspection')
            return valid
        with patch('managed_backups.healthy',side_effect=changed):
            latest=daily_backup(self.archive.path,self.directory,keep=1)
        self.assertTrue(latest.exists())
        self.assertEqual(old.read_bytes(),b'externally replaced after inspection')

    def test_retention_preserves_backup_with_sqlite_sidecars(self):
        old=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        sidecar=Path(str(old)+'-wal');sidecar.write_bytes(b'external')
        before=old.read_bytes()
        latest=daily_backup(self.archive.path,self.directory,keep=1)
        self.assertEqual(old.read_bytes(),before)
        self.assertEqual(sidecar.read_bytes(),b'external')
        self.assertEqual(managed_files(self.directory),[latest])

    def test_sidecar_appearing_during_health_check_prevents_pruning(self):
        from managed_backups import healthy
        old=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        sidecar=Path(str(old)+'-journal')
        def changed(path):
            valid=healthy(path)
            if path==old:sidecar.write_bytes(b'external')
            return valid
        with patch('managed_backups.healthy',side_effect=changed):
            latest=daily_backup(self.archive.path,self.directory,keep=1)
        self.assertTrue(old.exists());self.assertTrue(latest.exists())
        self.assertEqual(sidecar.read_bytes(),b'external')

    def test_managed_snapshot_avoids_second_copy_and_includes_committed_wal(self):
        import sqlite3
        db=sqlite3.connect(self.archive.path)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute("UPDATE sessions SET name='Committed WAL' WHERE id='a'");db.commit()
            with patch('archive_health.shutil.copyfileobj',side_effect=AssertionError('redundant file copy')):
                snapshot=daily_backup(self.archive.path,self.directory)
            self.assertTrue(snapshot.exists())
            from archive_health import read_only,sqlite_sidecars
            from contextlib import closing
            with closing(read_only(snapshot)) as check:
                self.assertEqual(check.execute('PRAGMA journal_mode').fetchone(),('delete',))
                self.assertEqual(check.execute("SELECT name FROM sessions WHERE id='a'").fetchone(),('Committed WAL',))
            self.assertFalse(sqlite_sidecars(snapshot))
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(),('wal',))
            self.assertEqual(Archive(snapshot).records()['a']['name'],'Committed WAL')
            self.assertFalse(list(self.directory.glob('.stage-*')))
        finally:db.close()

    def test_managed_snapshot_sync_failure_preserves_previous_backup(self):
        good=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        before=good.read_bytes()
        with patch('managed_backups.os.fsync',side_effect=OSError('sync failure')):
            with self.assertRaisesRegex(OSError,'sync failure'):
                daily_backup(self.archive.path,self.directory,keep=1)
        self.assertEqual(managed_files(self.directory),[good])
        self.assertEqual(good.read_bytes(),before)
        self.assertFalse(list(self.directory.glob('.stage-*')))

    def test_managed_snapshot_rejects_destination_collision_without_overwriting(self):
        from datetime import datetime,timezone
        good=self.rename_day(daily_backup(self.archive.path,self.directory),'20000101')
        now=datetime(2026,12,4,12,tzinfo=timezone.utc)
        ident='c'*32
        target=self.directory/f'sessions-{now.strftime("%Y%m%dT%H%M%S%fZ")}-{ident}.sqlite3'
        target.write_bytes(b'external file')
        with patch('managed_backups.datetime') as clock,patch('managed_backups.uuid4',return_value=SimpleNamespace(hex=ident)):
            clock.now.return_value=now
            with self.assertRaisesRegex(ValueError,'no longer safe'):
                daily_backup(self.archive.path,self.directory,keep=1)
        self.assertEqual(target.read_bytes(),b'external file')
        self.assertTrue(good.exists())
        self.assertFalse(list(self.directory.glob('.stage-*')))


class BackupLifecycleTests(unittest.TestCase):
    def test_updater_blocks_while_backup_active(self):
        ui=UpdateUI.__new__(UpdateUI)
        ui.app=SimpleNamespace(archive_backup_lock=threading.Lock(),running=False,
            pending=False,selecting=False,closing=False,update_busy=False,root=Mock())
        ui.app.root.grab_current.return_value=None
        ui.app.root.winfo_children.return_value=[]
        self.assertTrue(ui.idle())
        with ui.app.archive_backup_lock:
            self.assertFalse(ui.idle())

    def test_scheduler_retries_without_starting_while_busy(self):
        app=DiagnosticActions()
        app.archive=Mock()
        app.updates=Mock()
        app.updates.idle.return_value=False
        app.archive_backup_lock=threading.Lock()
        app.root=Mock()
        with patch('diagnostic_ui.threading.Thread') as thread:
            app.schedule_archive_backup()
            thread.assert_not_called()
        app.root.after.assert_called_once_with(300000,app.schedule_archive_backup)

    def test_thread_start_failure_releases_lock(self):
        app=DiagnosticActions()
        app.archive=SimpleNamespace(path=Path('sessions.sqlite3'))
        app.updates=Mock()
        app.updates.idle.return_value=True
        app.archive_backup_lock=threading.Lock()
        app.root=Mock()
        with patch('diagnostic_ui.threading.Thread',side_effect=RuntimeError('startup failure')):
            app.schedule_archive_backup()
        self.assertFalse(app.archive_backup_lock.locked())
        app.root.after.assert_called_once_with(300000,app.schedule_archive_backup)

    def test_backup_preparation_failure_releases_lock_and_schedules_retry(self):
        app=DiagnosticActions()
        app.archive=SimpleNamespace(path=Path('sessions.sqlite3'))
        app.updates=Mock();app.updates.idle.return_value=True
        app.archive_backup_lock=threading.Lock();app.root=Mock()
        with patch.object(app,'managed_backup_directory',side_effect=OSError('unavailable')),patch('diagnostic_ui.threading.Thread') as thread:
            app.schedule_archive_backup()
        thread.assert_not_called()
        self.assertFalse(app.archive_backup_lock.locked())
        app.root.after.assert_called_once_with(300000,app.schedule_archive_backup)

    def test_automatic_backup_timer_records_success_noop_and_failure(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        for value in (Path('backup.sqlite3'),None,OSError('disk unavailable')):
            with self.subTest(value=value):
                app=DiagnosticActions();app.archive=SimpleNamespace(path=Path('sessions.sqlite3'))
                app.updates=Mock();app.updates.idle.return_value=True
                app.archive_backup_lock=threading.Lock();app.root=Mock()
                with patch.object(app,'managed_backup_directory',return_value=Path('backups')),patch('diagnostic_ui.threading.Thread') as thread,patch('diagnostic_ui.performance',stats),patch('diagnostic_ui.daily_backup',return_value=value,side_effect=value if isinstance(value,Exception) else None) as backup:
                    app.schedule_archive_backup()
                    self.assertTrue(app.archive_backup_lock.locked())
                    thread.call_args.kwargs['target']()
                    backup.assert_called_once_with(app.archive.path,Path('backups'))
                    self.assertFalse(app.archive_backup_lock.locked())
                app.root.after.assert_called_once_with(3600000,app.schedule_archive_backup)
        report=stats.operation('archive_automatic_backup')
        self.assertEqual(report['calls'],3)
        self.assertEqual(report['errors'],1)
        self.assertEqual(report['thread_cpu_samples'],3)
        self.assertIn('archive_automatic_backup',stats.cpu_snapshot(sparse=True))
