"""Simulated capture replays use real guarded capture and actual glyph masks."""
import hashlib,tempfile,unittest,zipfile
from pathlib import Path
import numpy as np
from target_evidence import TargetEvidence,evidence_zip_bytes
from target_bar_audit import REGION
from target_native_lifecycle_replay import replay
from test_target_frame_candidate import named_fixture


class NativeLifecycleReplayTests(unittest.TestCase):
    def setUp(self):
        self.root=tempfile.TemporaryDirectory();self.addCleanup(self.root.cleanup)
        self.path=Path(self.root.name)/'bundle.zip'
        recorder=TargetEvidence()
        frames=[named_fixture()]*3+[np.zeros((45,160,3),np.uint8)]+[named_fixture()]*3
        for i,frame in enumerate(frames,1):
            self.assertTrue(recorder.record(f'2026-12-10T10:00:0{i}',frame,REGION))
        with zipfile.ZipFile(self.path,'w') as z:
            z.writestr('target-evidence.zip',evidence_zip_bytes(recorder.snapshot()))
        self.doc=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                      labels={str(i):dict(state='target',name='Kadif Werewolf') for i in range(1,8)})

    def test_real_capture_guards_and_native_reader_match_reference(self):
        r=replay(self.path,self.doc)
        self.assertEqual(r['samples'],7)
        self.assertEqual(r['diagnostics']['native_candidates'],6)
        self.assertEqual(r['diagnostics']['native_unwitnessed'],1)
        self.assertEqual(r['diagnostics']['rejected'],0)
        self.assertEqual(r['diagnostics']['submitted'],0)
        self.assertEqual(r['interval_comparison']['matching_us'],2000000)
        self.assertEqual(r['interval_comparison']['reference_only_us'],3000000)
        self.assertEqual(len(r['tracking']['spans']),2)

    def test_missing_label_breaks_continuity_and_digest_checked(self):
        self.doc['labels'].pop('2')
        r=replay(self.path,self.doc)
        self.assertEqual(r['labelled'],6)
        self.assertEqual(r['diagnostics']['samples'],6)
        self.assertEqual(r['interval_comparison']['matching_us'],1000000)
        with self.assertRaisesRegex(ValueError,'digest mismatch'):
            replay(self.path,dict(self.doc,sha256='0'*64))

if __name__=='__main__':unittest.main()
