"""First prospective target evidence, exact luminance masks, not RGB/OCR accuracy."""
import base64,hashlib,json,zlib,unittest
from collections import Counter
from pathlib import Path
from unittest.mock import Mock
import numpy as np
from target_tracking import target_name_mask_details,target_name_masks,read_target_name
from target_replay import _validated_labels

FIXTURES=Path(__file__).parent/'fixtures'
def cases():
    data=json.loads((FIXTURES/'reviewed_target_06355_0902_masks.json').read_text())
    labels=json.loads((FIXTURES/'reviewed_target_06355_0902.json').read_text())
    if labels['sha256']!=data['source_sha256']:raise ValueError('Source binding')
    raw=zlib.decompress(base64.b64decode(data['packed_zlib_base64'],validate=True))
    if len(raw)!=18048 or hashlib.sha256(raw).hexdigest()!=data['mask_sha256']:
        raise ValueError('Target mask integrity')
    size=(18*125+7)//8
    for index,sample_id in enumerate(data['ids']):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(index*2+j)*size:(index*2+j+1)*size],np.uint8),
               count=18*125).reshape(18,125).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Non-nested target mask')
        rgb=np.zeros((18,125,3),np.uint8);rgb[lo]=175;rgb[hi]=220
        yield sample_id,labels['labels'][str(sample_id)],rgb,lo,hi,data['red_row_27_counts'][index]

class FirstLiveTargetEvidenceTests(unittest.TestCase):
    def test_independent_labels_and_exact_target_geometry(self):
        counts=Counter()
        for i,label,rgb,lo,hi,_ in cases():
            masks,reason=target_name_mask_details(rgb)
            counts[label['state'],reason]+=1
            if label['state']=='target':
                self.assertEqual(label['name'],'Ol Mahum Captain')
                self.assertIsNotNone(masks)
                for actual,expected in zip(masks,(lo,hi)):
                    np.testing.assert_array_equal(actual,expected)
                self.assertFalse(np.array_equal(*masks))
                for mask in masks:
                    y,x=np.where(mask)
                    self.assertEqual((y.min(),y.max(),x.min(),x.max()),(6,15,9,103))
            else:self.assertIsNone(masks)
        self.assertEqual(counts,{('target','geometry_verified'):11,('no_target','empty'):20,
                                 ('unreadable','edge_pixels'):1})

    def test_no_target_and_overlay_are_rejected_before_ocr(self):
        for i,label,rgb,_,_,_ in cases():
            if label['state']=='target':continue
            reader=Mock(side_effect=AssertionError('unexpected OCR'))
            self.assertIsNone(read_target_name(rgb,ocr=reader),i)
            reader.assert_not_called()

    def test_verified_name_mask_calls_preserve_two_distinct_votes_without_health_authority(self):
        empty_red_target=[]
        for i,label,rgb,_,_,red in cases():
            if label['state']!='target':continue
            reader=Mock(return_value='Ol Mahum Captain')
            self.assertEqual(read_target_name(rgb,ocr=reader),'Ol Mahum Captain')
            self.assertEqual(reader.call_count,2)
            images=[np.asarray(c.args[0]) for c in reader.call_args_list]
            self.assertEqual(images[0].shape,(96,524))
            self.assertFalse(np.array_equal(*images))
            if not red:empty_red_target.append(i)
        self.assertEqual(empty_red_target,[79,80,81])

    def test_geometry_details_preserve_first_failing_threshold_and_public_contract(self):
        for rgb,reason in ((np.zeros((18,125,3),np.uint8),'empty'),
                           (np.full((18,125,3),255,np.uint8),'full'),
                           (np.zeros((2,3,3),np.uint8),'geometry')):
            self.assertEqual(target_name_mask_details(rgb),(None,reason))
            self.assertIsNone(target_name_masks(rgb))
        rgb=np.zeros((18,125,3),np.uint8);rgb[6:10,8:14]=175
        self.assertEqual(target_name_mask_details(rgb),(None,'empty'))

    def test_target_native_profile_isolated_runs_and_later_temporal_controls(self):
        from reviewed_target_glyphs import candidate,coverage,target_index
        expected={71:12,72:10,73:10,74:10,75:11,76:11,77:12,78:10,79:9,80:10,81:11}
        observed={}
        for i,label,rgb,lo,hi,_ in cases():
            report=coverage(rgb)
            value,reason=candidate(rgb)
            self.assertIsNone(value,i)
            if label['state']!='target':
                self.assertEqual(report['words'],[])
                continue
            self.assertEqual(report['status'],'layout_verified')
            self.assertEqual([w['width'] for w in report['words']],[9,37,39])
            runs=[run for w in report['words'] for run in w['runs']]
            self.assertEqual(len(runs),13)
            self.assertEqual(report['words'][2]['runs'][2],dict(width=9,status='boundary'))
            observed[i]=sum(v['status']=='verified' for v in runs)
            self.assertEqual(reason,'no_common_segmentation')
        self.assertEqual(observed,expected)
        self.assertEqual(sum(v for k,v in observed.items() if k!=71),104)
        for t in (160,190):
            index=target_index('target',t,10)
            self.assertEqual(sum(len(v) for v in index.values()),10)
            self.assertTrue(all(len(labels)==1 for b in index.values() for labels in b.values()))
            with self.assertRaises(TypeError):index[99]={}
        with self.assertRaises(ValueError):target_index('xp',235,12)

    def test_target_profile_records_match_explicit_reviewed_isolated_spans(self):
        from reviewed_target_glyphs import target_index
        _,_,_,lo,hi,_=next(c for c in cases() if c[0]==71)
        # Column coordinates refer to the original calibrated name crop.
        intervals=[('O',9,16),('l',17,18),('M',23,30),('a',32,37),('h',39,44),
                   ('u',46,51),('m',53,60),('C',65,70),('a',72,77),
                   ('a',89,94),('i',96,97),('n',99,104)]
        for t,mask in zip((160,190),(lo,hi)):
            index=target_index('target',t,10)
            for label,a,b in intervals:
                self.assertFalse(lo[:,a-1].any() or lo[:,b].any())
                self.assertTrue(mask[:,a].any() and mask[:,b-1].any())
                bits=np.packbits(mask[6:16,a:b]).tobytes()
                self.assertEqual(index[b-a][bits],{label})
            self.assertNotIn(np.packbits(mask[6:16,79:88]).tobytes(),index.get(9,{}))

    def test_target_profile_abstains_on_unreviewed_height_and_threshold_geometry(self):
        from target_name_geometry import name_layout
        from reviewed_target_glyphs import candidate
        rgb=np.zeros((18,125,3),np.uint8)
        rgb[4:13,5:12]=255
        self.assertEqual(name_layout(rgb),(None,'unreviewed_height'))
        rgb[13,5:12]=175
        self.assertEqual(name_layout(rgb),(None,'threshold_bounds'))
        rgb[13,5:12]=255
        rgb[4:14,25:31]=255
        self.assertEqual(name_layout(rgb),(None,'word_spacing'))
        self.assertEqual(candidate(rgb),(None,'word_spacing'))

    def test_native_replay_counts_distinct_pairs_without_invoking_ocr(self):
        import tempfile,hashlib
        from target_evidence import TargetEvidence
        from target_replay import replay
        data=TargetEvidence()
        labels={}
        for i,label,rgb,_,_,_ in cases():
            # TargetEvidence's bounded raw input requires frame-local name geometry.
            self.assertTrue(data.record('2026-12-09T10:00:00',rgb,
                dict(left=0,top=0,width=125,height=18)))
            labels[str(data.sequence)]=label
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'evidence.zip'
            data.export(path)
            doc=dict(schema=1,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),labels=labels)
            unexpected=Mock(side_effect=AssertionError('OCR must not run'))
            report=replay(path,doc,unexpected,native_only=True)
            unexpected.assert_not_called()
            self.assertEqual(report['counts'],dict(target_abstained=11,no_target_abstained=20,
                                                   unreadable_abstained=1))
            self.assertEqual(report['distinct_name_mask_pairs'],[dict(state='target',count=8)])
            self.assertEqual(report['reader'],'reviewed_target_native')
            self.assertIn(dict(state='target',status='verified',count=116),report['isolated_run_coverage'])
