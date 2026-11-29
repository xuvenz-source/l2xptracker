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
