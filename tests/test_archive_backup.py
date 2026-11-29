import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from archive_backup import backup_archive, restore_archive


class BackupTests(unittest.TestCase):
    def test_snapshot_and_retention(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'sessions.sqlite3'
            dest=Path(folder)/'backups'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.execute("INSERT INTO sessions VALUES ('first')")
                db.commit()
                first=backup_archive(source,dest,keep=1)
                db.execute("INSERT INTO sessions VALUES ('second')")
                db.commit()
                second=backup_archive(source,dest,keep=1)
            self.assertFalse(first.exists())
            self.assertEqual(list(dest.iterdir()),[second])
            with closing(sqlite3.connect(second)) as db:
                self.assertEqual(db.execute('SELECT id FROM sessions').fetchall(),[('first',),('second',)])

    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileNotFoundError):
                backup_archive(Path(folder)/'missing',Path(folder)/'backups')

    def test_wrong_database(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'other.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE other (id TEXT)')
            dest=Path(folder)/'backups'
            with self.assertRaises(ValueError):
                backup_archive(source,dest)
            self.assertEqual(list(dest.iterdir()),[])


    def test_restore_preserves_current_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT, name TEXT, kind TEXT, data TEXT)')
                db.execute('CREATE TABLE folders (id TEXT, name TEXT, parent TEXT)')
                db.execute('CREATE TABLE folder_placements (id TEXT, folder TEXT)')
                db.execute('CREATE TABLE history_preferences (key TEXT, value TEXT)')
                db.execute("INSERT INTO sessions VALUES ('old','Old','original','{}')")
                db.commit()
                old=backup_archive(source,root/'backups')
                db.execute("INSERT INTO sessions VALUES ('new','New','original','{}')")
                db.commit()
            recovery=restore_archive(source,old,root/'recovery')
            with closing(sqlite3.connect(source)) as db:
                self.assertEqual(db.execute('SELECT id FROM sessions').fetchall(),[('old',)])
            with closing(sqlite3.connect(recovery)) as db:
                self.assertEqual(db.execute('SELECT id FROM sessions').fetchall(),[('old',),('new',)])

    def test_invalid_restore_leaves_source_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.execute("INSERT INTO sessions VALUES ('keep')")
                db.commit()
            original=source.read_bytes()
            corrupt=root/'corrupt.sqlite3'
            corrupt.write_bytes(b'not a database')
            incompatible=root/'incompatible.sqlite3'
            with closing(sqlite3.connect(incompatible)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
            for candidate in (corrupt,incompatible):
                with self.subTest(candidate=candidate.name):
                    with self.assertRaises((ValueError,sqlite3.DatabaseError)):
                        restore_archive(source,candidate,root/'recovery')
                    self.assertEqual(source.read_bytes(),original)
                    self.assertFalse((root/'recovery').exists())

    def test_recovery_failure_prevents_restore(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT, name TEXT, kind TEXT, data TEXT)')
                db.execute('CREATE TABLE folders (id TEXT, name TEXT, parent TEXT)')
                db.execute('CREATE TABLE folder_placements (id TEXT, folder TEXT)')
                db.execute('CREATE TABLE history_preferences (key TEXT, value TEXT)')
                db.execute("INSERT INTO sessions VALUES ('old','Old','original','{}')")
                db.commit()
                old=backup_archive(source,root/'backups')
                db.execute("INSERT INTO sessions VALUES ('new','New','original','{}')")
                db.commit()
            original=source.read_bytes()
            with patch('archive_backup.backup_archive',side_effect=OSError('disk full')):
                with self.assertRaises(OSError):
                    restore_archive(source,old,root/'recovery')
            self.assertEqual(source.read_bytes(),original)

    def test_daily_backup_replaces_corrupt_snapshot(self):
        from archive_backup import daily_backup
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.execute("INSERT INTO sessions VALUES ('keep')")
                db.commit()
            first=daily_backup(source,root/'backups')
            self.assertIsNotNone(first)
            self.assertIsNone(daily_backup(source,root/'backups'))
            first.write_bytes(b'corrupt snapshot')
            replacement=daily_backup(source,root/'backups')
            self.assertIsNotNone(replacement)
            with closing(sqlite3.connect(replacement)) as db:
                self.assertEqual(db.execute('SELECT id FROM sessions').fetchall(),[('keep',)])
            self.assertIsNone(daily_backup(source,root/'backups'))

    def test_corrupt_snapshot_does_not_displace_healthy_history(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.commit()
            dest=root/'backups'
            first=backup_archive(source,dest,keep=2)
            damaged=dest/'sessions-99991231T235959999999Z.sqlite3'
            damaged.write_bytes(b'corrupt')
            second=backup_archive(source,dest,keep=2)
            self.assertTrue(first.exists())
            self.assertTrue(second.exists())
            third=backup_archive(source,dest,keep=2)
            self.assertFalse(first.exists())
            self.assertTrue(second.exists())
            self.assertTrue(third.exists())
            self.assertTrue(damaged.exists())

    def test_inventory_read_only(self):
        from archive_backup import backup_inventory
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            self.assertEqual(backup_inventory(root/'missing')['healthy'],0)
            source=root/'sessions.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.commit()
            dest=root/'backups'
            good=backup_archive(source,dest)
            bad=dest/'sessions-99991231T235959999999Z.sqlite3'
            bad.write_bytes(b'broken')
            before={p.name:p.read_bytes() for p in dest.iterdir()}
            data=backup_inventory(dest)
            self.assertEqual(data,dict(healthy=1,damaged_or_unreadable=1,
                total_bytes=sum(map(len,before.values())),latest=good.name))
            self.assertEqual(before,{p.name:p.read_bytes() for p in dest.iterdir()})

    def test_restore_rejects_duplicate_session_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            candidate=root/'candidate.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.commit()
            with closing(sqlite3.connect(candidate)) as db:
                db.execute('CREATE TABLE sessions (id TEXT, name TEXT, kind TEXT, data TEXT)')
                db.execute('CREATE TABLE folders (id TEXT, name TEXT, parent TEXT)')
                db.execute('CREATE TABLE folder_placements (id TEXT, folder TEXT)')
                db.execute('CREATE TABLE history_preferences (key TEXT, value TEXT)')
                db.executemany('INSERT INTO sessions VALUES (?,?,?,?)',
                    [('same','One','original','{}'),('same','Two','original','{}')])
                db.commit()
            before=source.read_bytes()
            with self.assertRaisesRegex(ValueError,'Duplicate session'):
                restore_archive(source,candidate,root/'recovery')
            self.assertEqual(source.read_bytes(),before)
            self.assertFalse((root/'recovery').exists())

    def test_invalid_session_payloads_preserve_current_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            candidate=root/'candidate.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.execute("INSERT INTO sessions VALUES ('keep')")
                db.commit()
            with closing(sqlite3.connect(candidate)) as db:
                db.execute('CREATE TABLE sessions (id TEXT, name TEXT, kind TEXT, data TEXT)')
                db.execute('CREATE TABLE folders (id TEXT, name TEXT, parent TEXT)')
                db.execute('CREATE TABLE folder_placements (id TEXT, folder TEXT)')
                db.execute('CREATE TABLE history_preferences (key TEXT, value TEXT)')
                before=source.read_bytes()
                for kind,payload in [('unknown','{}'),('merged','{}'),('merged','{"sources":[1]}'),('merged','{"sources":"abc"}')]:
                    with self.subTest(kind=kind,payload=payload):
                        db.execute('DELETE FROM sessions')
                        db.execute('INSERT INTO sessions VALUES (?,?,?,?)',('bad','Bad',kind,payload))
                        db.commit()
                        with self.assertRaises(ValueError):
                            restore_archive(source,candidate,root/'recovery')
                        self.assertEqual(source.read_bytes(),before)
                        self.assertFalse((root/'recovery').exists())

    def test_relationship_validation(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/'sessions.sqlite3'
            candidate=root/'candidate.sqlite3'
            with closing(sqlite3.connect(source)) as db:
                db.execute('CREATE TABLE sessions (id TEXT)')
                db.commit()
            before=source.read_bytes()
            with closing(sqlite3.connect(candidate)) as db:
                db.execute('CREATE TABLE sessions (id TEXT, name TEXT, kind TEXT, data TEXT)')
                db.execute('CREATE TABLE folders (id TEXT, name TEXT, parent TEXT)')
                db.execute('CREATE TABLE folder_placements (id TEXT, folder TEXT)')
                db.execute('CREATE TABLE history_preferences (key TEXT, value TEXT)')
                cases=[
                    ([('g',{'sources':['missing']})],[],[]),
                    ([('g',{'sources':['a','a']})],[],[]),
                    ([('g',{'sources':['a'],'children':['g']})],[],[]),
                    ([('g',{'sources':['a'],'children':['h']}),('h',{'sources':['a'],'children':['g']})],[],[]),
                    ([('g',{'sources':['a'],'children':['b']})],[],[]),
                    ([],[('f','Folder','f')],[]),
                    ([],[('f','Folder','missing')],[]),
                    ([],[('a','Folder','')],[]),
                    ([],[],[('a','missing')]),
                    ([],[],[('missing','')]),
                ]
                for groups,folders,placements in cases:
                    with self.subTest(groups=groups,folders=folders,placements=placements):
                        for table in ('sessions','folders','folder_placements'):
                            db.execute('DELETE FROM '+table)
                        db.executemany('INSERT INTO sessions VALUES (?,?,?,?)',
                            [('a','A','original','{}'),('b','B','original','{}')]+
                            [(i,i,'merged',json.dumps(data)) for i,data in groups])
                        db.executemany('INSERT INTO folders VALUES (?,?,?)',folders)
                        db.executemany('INSERT INTO folder_placements VALUES (?,?)',placements)
                        db.commit()
                        with self.assertRaises(ValueError):
                            restore_archive(source,candidate,root/'recovery')
                        self.assertEqual(source.read_bytes(),before)
                        self.assertFalse((root/'recovery').exists())
                db.execute('DELETE FROM folder_placements')
                db.execute('INSERT INTO sessions VALUES (?,?,?,?)',
                    ('g','Group','merged',json.dumps({'sources':['a','b']})))
                db.commit()
                recovery=restore_archive(source,candidate,root/'recovery')
                self.assertTrue(recovery.is_file())
                with closing(sqlite3.connect(source)) as restored:
                    self.assertEqual(restored.execute('SELECT COUNT(*) FROM sessions').fetchone(),(3,))
