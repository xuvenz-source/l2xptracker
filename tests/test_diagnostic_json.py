import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from diagnostic_json import write_report,save_report
from experimental_tahoma import report

class DiagnosticJsonTests(unittest.TestCase):
    def test_real_report_and_long_timeline_roundtrip(self):
        data=report()
        data['resource_monitor']={'samples':[{'i':i,'cpu':i/13,'name':'é','spikes':[]} for i in range(7200)],'peak':None}
        out=io.StringIO();write_report(data,out)
        self.assertEqual(json.loads(out.getvalue()),json.loads(json.dumps(data)))
        self.assertEqual(out.getvalue(),json.dumps(data,separators=(',',':'),allow_nan=False))
        self.assertLess(len(out.getvalue()),len(json.dumps(data,indent=2)))

    def test_atomic_save_preserves_old_report_on_invalid_value_or_replace_failure(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'report.json'
            save_report({'old':True},path)
            before=path.read_bytes()
            for value in (float('nan'),object()):
                with self.assertRaises((ValueError,TypeError)):
                    save_report({'samples':[1]*256+[value]},path)
                self.assertEqual(path.read_bytes(),before)
                self.assertEqual(list(Path(d).iterdir()),[path])
            with patch('diagnostic_json.os.replace',side_effect=OSError('disk')):
                with self.assertRaises(OSError):save_report({'new':True},path)
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(list(Path(d).iterdir()),[path])
            save_report({'new':True},path)
            self.assertEqual(json.loads(path.read_text()),{'new':True})


    def test_strict_metadata_rejects_duplicate_keys_and_nonfinite_constants(self):
        from diagnostic_json import strict_loads
        self.assertEqual(strict_loads(b'{"a":{"b":[1,true,null]}}'),{'a':{'b':[1,True,None]}})
        for raw in (b'{"a":1,"a":2}',b'{"a":{"b":1,"b":2}}',
                    b'{"a":NaN}',b'{"a":Infinity}',b'{"a":-Infinity}'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):strict_loads(raw)
