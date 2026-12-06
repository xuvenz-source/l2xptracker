"""A successful checkpoint must really persist the requested session."""
import tempfile,unittest
from pathlib import Path
from history import Archive

class CheckpointConflictTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.archive=Archive(Path(directory.name)/'sessions.sqlite3')

    def test_checkpoint_preserves_user_name_and_original_folder(self):
        a=self.archive
        first=a.create_folder('First')
        second=a.create_folder('Second')
        a.set_default_folder(first)
        a.save('one','Initial',{'events':[]})
        a.rename('one','Personal name')
        a.set_default_folder(second)
        a.save('one','Generated name',{'events':[1]})
        a.save('one','Generated name',{'events':[1]})
        record=a.organised_records()['one']
        self.assertEqual(record['name'],'Personal name')
        self.assertEqual(record['folder'],first)
        self.assertEqual(record['data'],{'events':[1]})

    def test_merged_id_conflict_reports_failure_without_overwrite(self):
        a=self.archive
        a.save('one','One',{})
        a.save('two','Two',{})
        merged=a.merge(['one','two'],'Group')
        before=a.organised_records()
        with self.assertRaisesRegex(ValueError,'non-original'):
            a.save(merged,'Checkpoint',{'events':[1]})
        self.assertEqual(a.organised_records(),before)

    def test_folder_id_conflict_preserves_archive_structure(self):
        a=self.archive
        folder=a.create_folder('Protected')
        a.set_default_folder(folder)
        before=a.organised_records()
        with self.assertRaisesRegex(ValueError,'folder'):
            a.save(folder,'Checkpoint',{})
        self.assertEqual(a.organised_records(),before)
        self.assertEqual(a.default_folder(),folder)
        with self.assertRaises(KeyError):a.record(folder)

    def test_serialization_failure_preserves_existing_payload(self):
        a=self.archive
        a.save('one','One',{'events':[1]})
        with self.assertRaises(TypeError):
            a.save('one','Changed',{'events':[object()]})
        self.assertEqual(a.record('one')['data'],{'events':[1]})
        self.assertEqual(a.record('one')['name'],'One')
