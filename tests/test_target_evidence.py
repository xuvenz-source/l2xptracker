import json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
from target_evidence import TargetEvidence,read_evidence,MAX_SAMPLES
from target_replay import replay


class TargetEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.frame=np.zeros((30,100,3),np.uint8)
        self.region=dict(left=2,top=2,width=80,height=14)
        self.e=TargetEvidence()

    def record(self):
        return self.e.record('2026-12-08T07:00:01',self.frame,self.region)

    def test_bounded_detached_raw_snapshots(self):
        for i in range(MAX_SAMPLES+2):
            self.frame.fill(i)
            self.assertTrue(self.record())
        self.assertEqual(self.e.dropped,2)
        snap=self.e.snapshot()
        self.assertEqual(snap['samples'][0][0]['id'],3)
        self.frame.fill(255)
        self.region['left']=6
        self.assertEqual(snap['samples'][0][1][0],2)
        snap['samples'][0][0]['name']['left']=8
        self.assertEqual(self.e.snapshot()['samples'][0][0]['name']['left'],2)

    def test_raw_byte_budget_and_invalid_input(self):
        self.frame=np.zeros((256,1024,3),np.uint8)
        for _ in range(20):self.assertTrue(self.record())
        self.assertLessEqual(self.e.bytes,8*1024*1024)
        self.assertGreater(self.e.dropped,0)
        self.frame=self.frame.astype(float)
        self.assertFalse(self.record())
        self.e.clear()
        self.assertEqual(self.e.snapshot(),dict(schema=1,dropped=0,samples=[]))

    def test_roundtrip_and_labeled_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'evidence.zip'
            for i in range(7):
                self.frame.fill(i);self.record()
            self.e.export(path)
            samples=read_evidence(path)
            self.assertEqual(len(samples),7)
            self.assertEqual(int(samples[4][1][0,0,0]),4)
            labels={'1':dict(state='target',name='Pincher'),
                    '2':dict(state='target',name='Pincher'),
                    '3':dict(state='target',name='Pincher'),
                    '4':dict(state='no_target'),'5':dict(state='unreadable'),
                    '6':dict(state='target',name='Ant')}
            reader=Mock(side_effect=['Pincher','Ant',None,'Ant',None,RuntimeError('OCR')])
            result=replay(path,labels,reader)
            self.assertEqual(result['counts'],dict(target_correct=1,target_wrong=1,target_abstained=1,
                no_target_false_name=1,unreadable_abstained=1,reader_errors=1,unlabeled=1))
            self.assertEqual(reader.call_args.args[0].shape,(14,80,3))
            with self.assertRaises(ValueError):replay(path,{'8':dict(state='no_target')},reader)

    def test_replay_rejects_digest_tampering_and_unexpected_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'evidence.zip';self.record();self.e.export(path)
            with zipfile.ZipFile(path) as z:
                manifest=json.loads(z.read('manifest.json'))
                png=z.read('frame-000001.png')
            manifest['samples'][0]['sha256']='0'*64
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('manifest.json',json.dumps(manifest))
                z.writestr('frame-000001.png',png)
            with self.assertRaises(ValueError):read_evidence(path)
            self.e.export(path)
            with zipfile.ZipFile(path,'a') as z:z.writestr('../unexpected','x')
            with self.assertRaises(ValueError):read_evidence(path)

    def test_failed_atomic_export_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'evidence.zip';path.write_bytes(b'old')
            self.record()
            with patch('target_evidence.os.replace',side_effect=OSError('locked')):
                with self.assertRaises(OSError):self.e.export(path)
            self.assertEqual(path.read_bytes(),b'old')
            self.assertEqual(list(Path(tmp).iterdir()),[path])

    def test_nested_bundle_replay_and_missing_component(self):
        from target_evidence import evidence_zip_bytes,read_bundle_evidence
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bundle.zip'
            self.record()
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('manifest.json','{}')
            with self.assertRaises(ValueError):read_bundle_evidence(path)
            with zipfile.ZipFile(path,'a') as z:
                z.writestr('target-evidence.zip',evidence_zip_bytes(self.e.snapshot()))
            result=replay(path,{'1':dict(state='target',name='Bee')},Mock(return_value='Bee'),bundle=True)
            self.assertEqual(result['counts'],dict(target_correct=1))

    def test_diverse_retention_preserves_rare_name_pixels_and_recent_tail(self):
        from target_evidence import RECENT_RESERVE
        self.e=TargetEvidence(diverse=True)
        self.frame.fill(12);self.record()
        self.frame.fill(34);self.record()
        for i in range(60):
            self.frame.fill(0)
            # Frame changes outside the name crop should not erase rare names.
            self.frame[0,0]=i
            self.record()
        snap=self.e.snapshot()
        ids=[meta['id'] for meta,_ in snap['samples']]
        self.assertEqual(ids,sorted(ids))
        self.assertIn(1,ids);self.assertIn(2,ids)
        self.assertEqual(ids[-RECENT_RESERVE:],list(range(63-RECENT_RESERVE,63)))
        self.assertEqual(len(ids),MAX_SAMPLES)
        self.assertEqual(self.e.summary()['unique_name_crops'],3)
        self.assertEqual(self.e.summary()['duplicate_evictions'],30)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'diverse.zip';self.e.export(path)
            self.assertEqual([m['id'] for m,_ in read_evidence(path)],ids)

    def test_frame_diversity_is_secondary_to_name_diversity_and_recent_tail(self):
        from target_evidence import RECENT_RESERVE
        self.e=TargetEvidence(diverse=True,preserve_frame_variants=True)
        self.frame.fill(10);self.record()
        self.frame.fill(20);self.record()
        self.frame[20,0]=99;self.record()
        self.frame[20,0]=0
        for _ in range(MAX_SAMPLES+10):self.record()
        snap=self.e.snapshot();ids=[m['id'] for m,_ in snap['samples']]
        self.assertTrue({1,2,3}.issubset(ids))
        self.assertEqual(ids[-RECENT_RESERVE:],list(range(self.e.sequence-RECENT_RESERVE+1,self.e.sequence+1)))
        report=self.e.summary()
        self.assertEqual(report['unique_name_crops'],2)
        self.assertEqual(report['unique_frame_variants'],4)
        self.assertEqual(report['frame_duplicate_evictions'],13)
        self.assertEqual(report['duplicate_evictions'],13)
        self.assertEqual(len(self.e.frame_identities),MAX_SAMPLES)
        self.e.clear()
        self.assertEqual(self.e.summary()['unique_frame_variants'],0)
        self.assertEqual(self.e.summary()['frame_duplicate_evictions'],0)
        self.assertFalse(self.e.frame_identities)

    def test_frame_diversity_falls_back_to_name_duplicates_when_all_frames_differ(self):
        self.e=TargetEvidence(diverse=True,preserve_frame_variants=True)
        self.frame.fill(42);self.record()
        for i in range(MAX_SAMPLES+3):
            self.frame.fill(0);self.frame[20,0]=i;self.record()
        ids=[m['id'] for m,_ in self.e.snapshot()['samples']]
        self.assertIn(1,ids)
        self.assertEqual(self.e.summary()['unique_frame_variants'],MAX_SAMPLES)
        self.assertEqual(self.e.summary()['frame_duplicate_evictions'],0)
        self.assertEqual(self.e.summary()['duplicate_evictions'],4)

    def test_diverse_retention_still_bounds_bytes_and_resets_metadata(self):
        self.e=TargetEvidence(diverse=True)
        self.frame=np.zeros((256,1024,3),np.uint8)
        for i in range(40):
            self.frame.fill(i%3)
            self.record()
        self.assertLessEqual(self.e.summary()['raw_bytes'],8*1024*1024)
        self.assertEqual(len(self.e.identities),self.e.count())
        self.e.clear()
        self.assertEqual(self.e.summary(),dict(retained=0,raw_bytes=0,dropped=0,
            unique_name_crops=0,duplicate_evictions=0))

    def test_bound_target_labels_reject_other_archive_and_validate_before_ocr(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'evidence.zip'
            self.record();self.record();self.e.export(path)
            doc=dict(schema=1,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                     labels={'1':dict(state='target',name='Bee'),'2':dict(state='no_target')})
            reader=Mock(return_value='Bee')
            result=replay(path,doc,reader)
            self.assertEqual(result['label_binding'],'sha256')
            self.assertEqual(result['counts'],dict(target_correct=1,no_target_false_name=1))
            reader.reset_mock()
            bad=dict(doc,labels={'1':dict(state='target',name='Bee'),'2':dict(state='target',name='')})
            with self.assertRaises(ValueError):replay(path,bad,reader)
            reader.assert_not_called()
            self.frame.fill(22);self.record();self.e.export(path)
            with self.assertRaises(ValueError):replay(path,doc,reader)
            reader.assert_not_called()

    def test_threshold_inputs_distinguish_identical_distinct_and_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'evidence.zip'
            self.frame[6:9,8:20]=255
            self.record()
            self.frame[6:9,20:24]=175
            self.record()
            self.frame.fill(0)
            self.record();self.e.export(path)
            labels={str(i):dict(state='target',name='Bee') for i in (1,2,3)}
            reader=Mock(return_value='Bee')
            result=replay(path,labels,reader)
            self.assertEqual(result['label_binding'],'legacy_unbound')
            self.assertEqual(result['threshold_inputs'],[
                dict(state='target',status='distinct',count=1),
                dict(state='target',status='identical',count=1),
                dict(state='target',status='unavailable',count=1)])
            self.assertEqual(result['counts'],{'target_correct':3})
            self.assertEqual(reader.call_count,3)

    def test_name_view_is_private_and_public_crop_still_owned(self):
        from target_tracking import _name_view,name_crop
        frame=np.arange(30*100*3,dtype=np.uint8).reshape(30,100,3)[:,::-1]
        view=_name_view(frame,self.region);owned=name_crop(frame,self.region)
        self.assertTrue(np.shares_memory(view,frame))
        self.assertFalse(np.shares_memory(owned,frame))
        np.testing.assert_array_equal(view,owned)
        self.e=TargetEvidence(diverse=True)
        self.assertTrue(self.e.record('2026-12-08T07:00:01',frame,self.region))
        first=self.e.snapshot()
        frame[:]=0
        self.assertNotEqual(first['samples'][0][1],frame.tobytes())
        self.assertEqual(first,self.e.snapshot())

    def test_target_pngs_are_stored_and_legacy_deflated_members_still_read(self):
        import io
        from target_evidence import evidence_zip_bytes
        self.frame[:]=np.random.default_rng(6356).integers(0,256,self.frame.shape,dtype=np.uint8)
        self.record();data=evidence_zip_bytes(self.e.snapshot())
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.getinfo('frame-000001.png').compress_type,zipfile.ZIP_STORED)
            members={n:z.read(n) for n in z.namelist()}
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for n,value in members.items():z.writestr(n,value)
        for raw in (data,out.getvalue()):
            samples=read_evidence(io.BytesIO(raw))
            self.assertEqual(len(samples),1)
            np.testing.assert_array_equal(samples[0][1],self.frame)

    def test_oversized_target_inputs_rejected_before_hash_or_zip_open(self):
        from target_evidence import MAX_BYTES,MAX_CONTAINER_BYTES,read_bundle_evidence
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'oversize.zip'
            for bundle,limit,read in ((False,2*MAX_BYTES,read_evidence),(True,MAX_CONTAINER_BYTES,read_bundle_evidence)):
                with path.open('wb') as f:f.truncate(limit+1)
                with patch('target_evidence.zipfile.ZipFile') as open_zip:
                    with self.assertRaisesRegex(ValueError,'archive size'):read(path)
                    open_zip.assert_not_called()
                labels=dict(schema=1,sha256='0'*64,labels={})
                with patch('target_replay.hashlib.file_digest') as digest:
                    with self.assertRaisesRegex(ValueError,'archive size'):replay(path,labels,Mock(),bundle=bundle)
                    digest.assert_not_called()

    def test_outer_bundle_rejects_duplicate_members_before_nested_read(self):
        import warnings
        from target_evidence import read_bundle_evidence,evidence_zip_bytes
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bundle.zip';self.record()
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',UserWarning)
                with zipfile.ZipFile(path,'w') as z:
                    z.writestr('manifest.json','{}');z.writestr('manifest.json','{}')
                    z.writestr('target-evidence.zip',evidence_zip_bytes(self.e.snapshot()))
            with self.assertRaisesRegex(ValueError,'duplicate'):read_bundle_evidence(path)


    def test_target_manifest_duplicate_keys_are_rejected_before_image_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'evidence.zip';self.record();self.e.export(path)
            with zipfile.ZipFile(path) as z:
                members={n:z.read(n) for n in z.namelist()}
            members['manifest.json']=members['manifest.json'].decode().replace('"schema": 1','"schema": 1, "schema": 1',1)
            with zipfile.ZipFile(path,'w') as z:
                for n,data in members.items():z.writestr(n,data)
            with patch('target_evidence.Image.open') as image:
                with self.assertRaisesRegex(ValueError,'Duplicate'):read_evidence(path)
                image.assert_not_called()
