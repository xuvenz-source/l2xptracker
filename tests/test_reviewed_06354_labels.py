"""Independently transcribed labels for the two retained 0.63.54 cohorts."""
import json,unittest
from pathlib import Path
from replay_diagnostic_zip import validate_labels

class Reviewed06354Tests(unittest.TestCase):
    def test_archive_binding_and_complete_review_coverage(self):
        for suffix,digest,n in (
            ('1529','d635c965652e07a50acc5d5be76296deb6add96fae3a150abe50341b7139ae0b',23),
            ('1555','1776a71e5d64211d4dee34a5f37358c079986a9a769f9ef4b59e5b44d0050b2c',12)):
            doc=json.loads((Path(__file__).parent/'fixtures'/f'reviewed_chat_06354_{suffix}.json').read_text(encoding='utf-8'))
            rows=[f'row-{i:02}' for i in range(1,n+1)]
            labels=validate_labels(doc,digest,rows)
            self.assertEqual(set(labels),set(rows))
            self.assertEqual(len(labels),n)
            self.assertTrue(all(v['state']=='reward' for v in labels.values()))
            with self.assertRaises(ValueError):validate_labels(doc,'0'*64,rows)
