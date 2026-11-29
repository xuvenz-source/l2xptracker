import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from dataclasses import replace
from review import ReviewQueue,ReviewGroups
from history import Archive
from test_v016 import data


class ReviewCacheTests(unittest.TestCase):
    def test_only_new_or_changed_reviews_classified(self):
        q=ReviewQueue()
        first=q.add('t','first',category='xp')
        second=q.add('t','second',category='adena')
        cache=ReviewGroups()
        classify=Mock(side_effect=lambda r:r.category)
        self.assertEqual(cache.groups(q,classify),{1:'xp',2:'adena'})
        self.assertEqual(cache.groups(q,classify),{1:'xp',2:'adena'})
        self.assertEqual(classify.call_count,2)
        q.discard(first.id)
        q.pending[second.id]=replace(second,category='item')
        q.add('t','third',category='consumable')
        self.assertEqual(cache.groups(q,classify),{2:'item',3:'consumable'})
        self.assertEqual(classify.call_count,4)
        self.assertNotIn(1,cache.entries)

    def test_new_session_does_not_reuse_identical_review_ids(self):
        cache=ReviewGroups()
        classify=Mock(side_effect=lambda r:r.category)
        a=ReviewQueue();a.add('t','first',category='xp')
        b=ReviewQueue();b.add('t','second',category='adena')
        self.assertEqual(cache.groups(a,classify),{1:'xp'})
        self.assertEqual(cache.groups(b,classify),{1:'adena'})
        self.assertEqual(classify.call_count,2)


class CheckpointTests(unittest.TestCase):
    def test_compact_checkpoint_preserves_contents_and_name(self):
        with tempfile.TemporaryDirectory() as d:
            archive=Archive(Path(d)/'sessions.sqlite3')
            record=data(60,100,20)
            archive.save('a','Original',record)
            with archive.db() as db:
                raw=db.execute('SELECT data FROM sessions WHERE id=?',('a',)).fetchone()[0]
            self.assertEqual(json.loads(raw),json.loads(json.dumps(record)))
            self.assertLess(len(raw),len(json.dumps(record)))
            before=archive.path.read_bytes()
            archive.save('a','Do not rename',record)
            self.assertEqual(archive.path.read_bytes(),before)
            self.assertEqual(archive.records()['a']['name'],'Original')
            archive.save('a','Do not rename',dict(record,seconds=120))
            self.assertEqual(archive.summary('a')['seconds'],120)
            self.assertTrue(archive.inspect()['ok'])

    def test_serialization_failure_precedes_database_transaction(self):
        with tempfile.TemporaryDirectory() as d:
            archive=Archive(Path(d)/'sessions.sqlite3')
            with patch.object(archive,'db',side_effect=AssertionError('database opened')):
                with self.assertRaises(TypeError):
                    archive.save('a','Original',{'invalid':object()})
