import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from archive_backup import backup_archive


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
