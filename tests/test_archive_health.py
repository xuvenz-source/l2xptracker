import json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from history import Archive
from archive_health import cycle_nodes,group_cycles
from test_v016 import data

class ArchiveHealthTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.arc=Archive(self.root/'sessions.sqlite3')
        for key in ('a','b'):self.arc.save(key,key,data(100,20,30))
    def test_clean_archive_and_read_only(self):
        folder=self.arc.create_folder('Farm');self.arc.move_entries(['a','b'],folder)
        group=self.arc.merge(['a','b'],'Report')
        before=self.arc.path.read_bytes()
        report=self.arc.inspect()
        self.assertTrue(report['ok'],report);self.assertEqual(report['counts']['original'],2)
        self.assertEqual(report['counts']['merged'],1)
        self.assertEqual(self.arc.path.read_bytes(),before)
        self.assertEqual(self.arc.summary(group)['seconds'],200)
    def test_corrupt_metadata_reported_not_repaired(self):
        with self.arc.db() as db:
            db.execute('INSERT INTO sessions VALUES (?,?,?,?)',('bad','Bad','original','not json'))
            db.execute('INSERT INTO sessions VALUES (?,?,?,?)',('g','Group','merged',json.dumps(dict(sources=['a','a','missing'],children=['g']))))
            db.execute('INSERT INTO folders VALUES (?,?,?)',('f','Folder','f'))
        r=self.arc.inspect()
        self.assertFalse(r['ok'])
        for key in ('invalid_session_json','duplicate_group_sources','missing_or_invalid_source','folder_cycle_nodes','group_cycle_back_targets'):
            self.assertGreater(r['issues'][key],0)
        # Invalid JSON is reported independently of the missing-source guard.
        with self.arc.db() as db:db.execute("DELETE FROM sessions WHERE id='bad'")
        with self.assertRaisesRegex(ValueError,'missing or invalid'):self.arc.summary('g')
    def test_backup_is_consistent_and_never_overwrites(self):
        group=self.arc.merge(['a','b'],'Report')
        out=self.root/'backup.sqlite3';self.arc.backup(out)
        other=Archive(out);self.assertEqual(other.records(),self.arc.records())
        self.assertEqual(other.summary(group)['seconds'],200)
        self.arc.rename('a','Changed')
        self.assertEqual(other.records()['a']['name'],'a')
        with self.assertRaises(FileExistsError):self.arc.backup(out)
        with self.assertRaises(ValueError):self.arc.backup(self.arc.path)
    def test_backup_includes_committed_wal(self):
        db=sqlite3.connect(self.arc.path)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute("UPDATE sessions SET name='WAL committed' WHERE id='a'");db.commit()
            out=self.root/'wal-copy.sqlite3';self.arc.backup(out)
            from archive_health import read_only,sqlite_sidecars
            from contextlib import closing
            with closing(read_only(out)) as check:
                self.assertEqual(check.execute('PRAGMA journal_mode').fetchone(),('delete',))
                self.assertEqual(check.execute("SELECT name FROM sessions WHERE id='a'").fetchone(),('WAL committed',))
            self.assertFalse(sqlite_sidecars(out))
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone(),('wal',))
            self.assertEqual(Archive(out).records()['a']['name'],'WAL committed')
        finally:db.close()
    def test_merge_reads_inside_transaction(self):
        original=self.arc._organised
        def checked(db,*,structure_only=False):
            self.assertTrue(db.in_transaction)
            self.assertTrue(structure_only)
            return original(db,structure_only=structure_only)
        with patch.object(self.arc,'_organised',side_effect=checked),patch.object(self.arc,'organised_records',side_effect=AssertionError('outside transaction')):
            group=self.arc.merge(['a','b'],'Group')
        self.assertEqual(self.arc.summary(group)['seconds'],200)
    def test_cycle_checks_are_iterative(self):
        chain={str(i):str(i+1) for i in range(2000)};chain['2000']='1999'
        self.assertEqual(cycle_nodes(chain),{'1999','2000'})
        self.assertEqual(group_cycles({'a':['b','c'],'b':['c'],'c':[]}),set())
        self.assertTrue(group_cycles({'a':['b'],'b':['a']}))

    def test_backup_refuses_destination_with_existing_sidecars(self):
        out=self.root/'backup.sqlite3'
        for suffix in ('-wal','-shm','-journal'):
            with self.subTest(suffix=suffix):
                sidecar=Path(str(out)+suffix)
                sidecar.write_bytes(b'preserve')
                with self.assertRaisesRegex(ValueError,'sidecars'):self.arc.backup(out)
                self.assertFalse(out.exists())
                self.assertEqual(sidecar.read_bytes(),b'preserve')
                sidecar.unlink()
        self.arc.backup(out)
        self.assertEqual(Archive(out).records(),self.arc.records())

    def test_backup_never_creates_a_live_archive_sidecar(self):
        for suffix in ('-wal','-shm','-journal'):
            with self.subTest(suffix=suffix):
                path=Path(str(self.arc.path)+suffix)
                self.assertFalse(path.exists())
                with self.assertRaisesRegex(ValueError,'sidecars'):self.arc.backup(path)
                self.assertFalse(path.exists())

    def test_backup_rechecks_sidecars_after_staging(self):
        from archive_health import sqlite_sidecars
        out=self.root/'backup.sqlite3'
        calls=[]
        def appeared(path):
            calls.append(path)
            if len(calls)==2:Path(str(path)+'-wal').write_bytes(b'external')
            return sqlite_sidecars(path)
        with patch('archive_health.sqlite_sidecars',side_effect=appeared):
            with self.assertRaisesRegex(ValueError,'now has'):self.arc.backup(out)
        self.assertFalse(out.exists())
        self.assertEqual(Path(str(out)+'-wal').read_bytes(),b'external')
        self.assertFalse(list(self.root.glob('.l2-history-*')))

    def test_large_shared_groups_validate_source_membership_once(self):
        from archive_health import group_issues
        class CountingList(list):
            traversals=0
            def __iter__(self):
                self.traversals+=1
                return super().__iter__()
        originals=[str(i) for i in range(1000)]
        shared=CountingList(originals)
        groups={'shared':dict(sources=shared,children=originals)}
        for i in range(100):
            groups['parent-'+str(i)]=dict(sources=CountingList(originals),children=['shared'])
        sessions=dict.fromkeys(originals,'original')
        sessions.update(dict.fromkeys(groups,'merged'))
        self.assertFalse(any(group_issues(sessions,groups).values()))
        self.assertEqual(shared.traversals,2)
        self.assertTrue(all(g['sources'].traversals==2 for g in groups.values()))

    def test_group_source_cache_preserves_invalid_children_and_duplicate_counts(self):
        from archive_health import group_issues
        sessions={'a':'original','b':'original','empty':'merged','bad':'merged','child':'merged','parent':'merged'}
        groups={
            'empty':dict(sources=[]),
            'bad':dict(sources=[['a']]),
            'child':dict(sources=['b'],children=['b']),
            'parent':dict(sources=['a','a','missing'],children=['empty','bad','child','missing','a','a','parent'])}
        result=group_issues(sessions,groups)
        self.assertEqual({k:v for k,v in result.items() if v},{
            'invalid_group_sources':2,'duplicate_group_sources':1,
            'missing_or_invalid_source':1,'duplicate_group_children':1,
            'invalid_group_child_reference':3,'group_cycle_back_targets':1})

    def test_forward_group_references_reuse_membership_without_changing_issue_counts(self):
        from archive_health import group_issues
        from benchmark_history import _eager_group_issues
        groups={
            'parent':dict(sources=['a','b'],children=['child','a','bad','empty']),
            'child':dict(sources=['a'],children=['a']),
            'bad':dict(sources=[{}],children=['a']),
            'empty':dict(sources=[]),
            'other':dict(sources=['a','b'],children=['child','b']),
        }
        sessions={'a':'original','b':'original',**dict.fromkeys(groups,'merged')}
        self.assertEqual(group_issues(sessions,groups),_eager_group_issues(sessions,groups))
        self.assertEqual(group_issues(sessions,dict(reversed(list(groups.items())))),_eager_group_issues(sessions,groups))
