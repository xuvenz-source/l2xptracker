import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from history import Archive
from instance_lock import InstanceLease
from archive_restore import restore_offline
from test_v016 import data


class OfflineRestoreTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.live=Archive(self.root/'sessions.sqlite3')
        self.live.save('a','A',data(100,20,30))
        self.live.save('b','B',data(100,30,40))
        self.group=self.live.merge(['a','b'],'Group')
        self.candidate=self.root/'backup.sqlite3'
        self.live.backup(self.candidate)
        self.live.save('a','A',data(100,90,100))
        self.recovery=self.root/'session-recovery'

    def restore(self):
        return restore_offline(self.live.path,self.candidate,self.recovery)

    def test_restore_preserves_current_history_and_remains_writable(self):
        before=self.candidate.read_bytes()
        recovery=self.restore()
        self.assertTrue(recovery.is_file())
        self.assertEqual(Archive(recovery).summary(self.group)['totals']['You','XP / SP'],120)
        self.assertEqual(self.live.summary(self.group)['totals']['You','XP / SP'],50)
        self.live.save('a','New name',data(150,40,60))
        self.assertEqual(self.live.records()['a']['name'],'A')
        self.assertEqual(self.live.summary(self.group)['totals']['You','XP / SP'],70)
        self.assertTrue(self.live.inspect()['ok'])
        self.assertEqual(self.candidate.read_bytes(),before)

    def test_invalid_candidate_does_not_touch_current_archive(self):
        Archive(self.candidate).save('a','A',{})
        before=self.live.path.read_bytes()
        with self.assertRaisesRegex(ValueError,'failed validation'):
            self.restore()
        self.assertEqual(self.live.path.read_bytes(),before)
        self.assertFalse(self.recovery.exists())

    def test_recovery_failure_prevents_replacement(self):
        before=self.live.path.read_bytes()
        from archive_health import backup_archive
        def fail_recovery(source,destination):
            if Path(source)==self.live.path:
                raise OSError('recovery disk full')
            return backup_archive(source,destination)
        with patch('archive_restore.backup_archive',side_effect=fail_recovery):
            with self.assertRaisesRegex(OSError,'disk full'):
                self.restore()
        self.assertEqual(self.live.path.read_bytes(),before)
        self.assertEqual(list(self.recovery.iterdir()),[])

    def test_failed_replacement_retains_recovery(self):
        before=self.live.path.read_bytes()
        import os
        replace=os.replace
        def fail_live(source,destination):
            if Path(destination)==self.live.path:
                raise OSError('file locked')
            return replace(source,destination)
        with patch('archive_restore.os.replace',side_effect=fail_live):
            with self.assertRaisesRegex(OSError,'file locked'):
                self.restore()
        self.assertEqual(self.live.path.read_bytes(),before)
        copies=list(self.recovery.glob('pre-restore-*.sqlite3'))
        self.assertEqual(len(copies),1)
        self.assertEqual(Archive(copies[0]).summary(self.group)['totals']['You','XP / SP'],120)

    def test_active_tracker_lease_prevents_restore(self):
        lease=InstanceLease(self.live.path)
        self.assertTrue(lease.acquire())
        try:
            with self.assertRaisesRegex(RuntimeError,'Close the tracker'):
                self.restore()
        finally:lease.release()
        self.assertFalse(self.recovery.exists())

    def test_sqlite_sidecar_prevents_restore(self):
        sidecar=Path(str(self.live.path)+'-wal')
        sidecar.write_bytes(b'outstanding WAL')
        with self.assertRaisesRegex(ValueError,'sidecars'):
            self.restore()
        self.assertEqual(sidecar.read_bytes(),b'outstanding WAL')
        self.assertFalse(self.recovery.exists())

    def test_same_file_rejected(self):
        with self.assertRaisesRegex(ValueError,'onto itself'):
            restore_offline(self.live.path,self.live.path,self.recovery)
        self.assertFalse(self.recovery.exists())

    def test_live_archive_change_during_recovery_never_overwritten(self):
        from archive_health import backup_archive
        def changed(source,destination):
            saved=backup_archive(source,destination)
            if Path(source)==self.live.path:
                self.live.save('a','A',data(100,777,100))
            return saved
        with patch('archive_restore.backup_archive',side_effect=changed):
            with self.assertRaisesRegex(ValueError,'changed during restore'):
                self.restore()
        self.assertEqual(self.live.summary(self.group)['totals']['You','XP / SP'],807)
        copies=list(self.recovery.glob('pre-restore-*.sqlite3'))
        self.assertEqual(len(copies),1)
        self.assertEqual(Archive(copies[0]).summary(self.group)['totals']['You','XP / SP'],120)

    def test_dangling_sidecar_link_blocks_restore(self):
        sidecar=Path(str(self.live.path)+'-journal')
        try:sidecar.symlink_to(self.root/'missing')
        except OSError:self.skipTest('Symbolic links unavailable')
        before=self.live.path.read_bytes()
        with self.assertRaisesRegex(ValueError,'sidecars'):self.restore()
        self.assertTrue(sidecar.is_symlink())
        self.assertEqual(self.live.path.read_bytes(),before)
        self.assertFalse(self.recovery.exists())

    def test_recovery_destination_collision_preserves_existing_file(self):
        from datetime import datetime,timezone
        from types import SimpleNamespace
        stamp=datetime(2026,12,4,12,tzinfo=timezone.utc)
        ident='d'*32
        self.recovery.mkdir()
        existing=self.recovery/f'pre-restore-{stamp.strftime("%Y%m%dT%H%M%S%fZ")}-{ident}.sqlite3'
        existing.write_bytes(b'previous recovery')
        before=self.live.path.read_bytes()
        with patch('archive_restore.datetime') as clock,patch('archive_restore.uuid4',return_value=SimpleNamespace(hex=ident)):
            clock.now.return_value=stamp
            with self.assertRaisesRegex(ValueError,'destination is no longer safe'):self.restore()
        self.assertEqual(existing.read_bytes(),b'previous recovery')
        self.assertEqual(self.live.path.read_bytes(),before)
