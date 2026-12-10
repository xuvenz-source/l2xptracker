"""Bound replay tests: labels score candidates, never select them."""
import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import Mock
import numpy as np
from target_evidence import TargetEvidence,evidence_zip_bytes
from target_icon_replay import replay
from target_bar_audit import REGION
from test_target_icon_witness import fixture


class IconReplayTests(unittest.TestCase):
    def setUp(self):
        self.root=tempfile.TemporaryDirectory();self.addCleanup(self.root.cleanup)
        self.path=Path(self.root.name)/'bundle.zip'
        recorder=TargetEvidence()
        for i,frame in enumerate((fixture(),np.zeros((45,160,3),np.uint8),fixture()),1):
            self.assertTrue(recorder.record(f'2026-12-10T10:00:0{i}',frame,REGION))
        with zipfile.ZipFile(self.path,'w') as z:
            z.writestr('target-evidence.zip',evidence_zip_bytes(recorder.snapshot()))
        self.doc=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),labels={
            '1':dict(state='target',name='Bee'),'2':dict(state='no_target'),'3':dict(state='target',name='Ant')})

    def test_gate_withholds_only_unwitnessed_candidate(self):
        reader=Mock(side_effect=['Bee','Bee','Bee'])
        result=replay(self.path,self.doc,name_reader=reader)
        self.assertEqual(reader.call_count,3)
        self.assertEqual(result['counts'],{'target_witness':2,'no_target_abstained':1})
        self.assertEqual(result['name_comparison']['ungated'],{'target_correct':1,'no_target_false_name':1,'target_wrong':1})
        self.assertEqual(result['name_comparison']['gated'],{'target_correct':1,'no_target_abstained':1,'target_wrong':1})
        self.assertIsNone(result['details'][1]['gated_name'])
        self.assertEqual(result['details'][2]['gated_name'],'Bee')

    def test_unknown_presence_breaks_confirmed_interval(self):
        recorder=TargetEvidence()
        frames=[fixture()]*3+[np.zeros((45,160,3),np.uint8)]+[fixture()]*3
        for i,frame in enumerate(frames,1):
            self.assertTrue(recorder.record(f'2026-12-10T10:00:0{i}',frame,REGION))
        with zipfile.ZipFile(self.path,'w') as z:
            z.writestr('target-evidence.zip',evidence_zip_bytes(recorder.snapshot()))
        doc=dict(schema=1,sha256=hashlib.sha256(self.path.read_bytes()).hexdigest(),
                 labels={str(i):dict(state='target',name='Bee') for i in range(1,8)})
        result=replay(self.path,doc,name_reader=lambda *args:'Bee')['continuity_comparison']
        self.assertEqual(result['ungated']['interval_comparison']['matching_us'],5000000)
        self.assertEqual(result['gated']['interval_comparison']['matching_us'],2000000)
        self.assertEqual(result['gated']['interval_comparison']['reference_only_us'],3000000)
        self.assertEqual(result['gated']['interval_comparison']['candidate_intervals'],2)
        self.assertEqual(result['gated']['interval_comparison']['candidate_only_us'],0)

    def test_wrong_digest_and_training_source_rejected(self):
        with self.assertRaisesRegex(ValueError,'training cohort'):replay(self.path,self.doc,training=True)
        bad=dict(self.doc,sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'digest mismatch'):replay(self.path,bad)

    def test_unlabelled_frames_never_inflate_scores(self):
        self.doc['labels'].pop('2')
        reader=Mock(return_value='Bee')
        result=replay(self.path,self.doc,name_reader=reader)
        self.assertEqual(result['counts'],{'target_witness':2,'unlabelled':1})
        self.assertEqual(reader.call_count,2)

if __name__=='__main__':unittest.main()
