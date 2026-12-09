"""Independently transcribed labels for the two retained 0.63.54 cohorts."""
import json,unittest
from pathlib import Path
from replay_diagnostic_zip import validate_labels

class Reviewed06354Tests(unittest.TestCase):
    def test_archive_binding_and_complete_review_coverage(self):
        for suffix,digest,n in (
            ('1529','d635c965652e07a50acc5d5be76296deb6add96fae3a150abe50341b7139ae0b',23),
            ('1555','1776a71e5d64211d4dee34a5f37358c079986a9a769f9ef4b59e5b44d0050b2c',12),
            ('1716_bundle','1ecdd6573ee7db2a9e02dfc56ed9c79c05d3039d0b1975ca503077059333c382',27),
            ('1716_ocr','6d97f79cb2a966b8816d992a884d036d2139797d1e0a7df6e327e60bfb974f4b',27)):
            doc=json.loads((Path(__file__).parent/'fixtures'/f'reviewed_chat_06354_{suffix}.json').read_text(encoding='utf-8'))
            rows=[f'row-{i:02}' for i in range(1,n+1)]
            labels=validate_labels(doc,digest,rows)
            self.assertEqual(set(labels),set(rows))
            self.assertEqual(len(labels),n)
            self.assertTrue(all(v['state']=='reward' for v in labels.values()))
            with self.assertRaises(ValueError):validate_labels(doc,'0'*64,rows)

    def test_latest_duplicate_archive_labels_remain_equal_but_archive_bound(self):
        root=Path(__file__).parent/'fixtures'
        a=json.loads((root/'reviewed_chat_06354_1716_bundle.json').read_text(encoding='utf-8'))
        b=json.loads((root/'reviewed_chat_06354_1716_ocr.json').read_text(encoding='utf-8'))
        self.assertNotEqual(a['sha256'],b['sha256'])
        self.assertEqual(a['labels'],b['labels'])
        self.assertEqual(sum(a['labels'][f'row-{i:02}']['event'][3] for i in range(1,7)),490)
        from reviewed_native_audit import comparison_summary
        rows=[dict(kind=label['event'][0],status='compared',comparison={'strict':'correct','paired_line':'correct'})
              for label in a['labels'].values() if label['event'][0]=='consumable']
        report=comparison_summary(rows)
        self.assertEqual(report['transitions'],[dict(kind='consumable',baseline='strict',alternate='paired_line',
            rows=2,comparable=2,counts=[dict(baseline='correct',alternate='correct',count=2)])])
