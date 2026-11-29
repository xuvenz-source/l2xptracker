import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from history import Archive, review_queue
from archive_health import inspect_archive
from test_v016 import data


class ArchiveValidationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.archive=Archive(self.root/'sessions.sqlite3')
        self.archive.save('a','A',data(100,20,30))

    def test_missing_primary_key_rejected(self):
        with self.archive.db() as db:
            db.execute('ALTER TABLE sessions RENAME TO old_sessions')
            db.execute('CREATE TABLE sessions (id TEXT, name TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL)')
            db.execute('INSERT INTO sessions SELECT * FROM old_sessions')
            db.execute('DROP TABLE old_sessions')
            self.assertEqual(db.execute('PRAGMA quick_check').fetchone(),('ok',))
        before=self.archive.path.read_bytes()
        result=self.archive.inspect()
        self.assertFalse(result['ok'])
        self.assertEqual(result['issues']['incompatible_archive_schema'],1)
        self.assertEqual(self.archive.path.read_bytes(),before)
        with self.assertRaises(sqlite3.OperationalError):
            self.archive.save('a','A',data(200,40,60))

    def test_missing_table_and_unexpected_trigger(self):
        with self.archive.db() as db:
            db.execute('CREATE TRIGGER unexpected AFTER INSERT ON sessions BEGIN SELECT 1; END')
        self.assertIn('unexpected_schema_objects',self.archive.inspect()['issues'])
        with self.archive.db() as db:
            db.execute('DROP TRIGGER unexpected')
            db.execute('DROP TABLE folders')
        self.assertIn('missing_archive_table',self.archive.inspect()['issues'])

    def test_invalid_original_and_review_payloads(self):
        cases=[
            ({},'invalid_original_shape'),
            (dict(data(100,20,30),next_review=0),'invalid_review_state'),
            (dict(data(100,20,30),reviews=[{'id':1}],next_review=2),'invalid_review_state'),
            (dict(data(100,20,30),reviews=[dict(id=1,timestamp='t',text='partial',event_index=99)],next_review=2),'invalid_review_state'),
            (dict(data(100,20,30),raw=[['t','parsed',123]]),'invalid_raw_shape'),
        ]
        for payload,issue in cases:
            with self.subTest(issue=issue,payload=payload):
                self.archive.save('a','A',payload)
                self.assertIn(issue,self.archive.inspect()['issues'])

    def test_legacy_partial_review_and_checkpoint_after_backup(self):
        original=data(100,20,30)
        original['events'][0]=(original['start'],'xp','You','XP / SP',20,None,'partial')
        original['reviews']=[dict(id=1,timestamp=original['start'],text='partial',event_index=0,xp_counted=20)]
        original['next_review']=2
        self.archive.save('a','A',original)
        self.archive.save('b','B',data(100,30,40))
        folder=self.archive.create_folder('Farm')
        self.archive.move_entries(['a','b'],folder)
        self.archive.set_default_folder(folder)
        group=self.archive.merge(['a','b'],'Group')
        self.assertTrue(self.archive.inspect()['ok'])
        path=self.root/'backup.sqlite3'
        self.archive.backup(path)
        self.assertTrue(inspect_archive(path)['ok'])
        restored=Archive(path)
        self.assertEqual(review_queue(restored.records()['a']['data']).next_id,2)
        self.assertEqual(restored.summary(group)['totals']['You','XP / SP'],50)
        restored.save('a','Checkpoint',data(150,50,60))
        self.assertEqual(restored.records()['a']['name'],'A')
        self.assertEqual(restored.summary(group)['totals']['You','XP / SP'],80)
        restored.save('c','C',data(100,10,20))
        self.assertEqual(restored.organised_records()['c']['folder'],folder)
        self.assertTrue(restored.inspect()['ok'])
        self.assertEqual(self.archive.summary(group)['totals']['You','XP / SP'],50)
