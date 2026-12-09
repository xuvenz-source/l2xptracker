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

    def test_word_level_candidates_do_not_accept_incomplete_target_name(self):
        from reviewed_target_glyphs import candidate,word_candidates
        rgb=next(c[2] for c in cases() if c[0]==71)
        words=word_candidates(rgb)
        self.assertEqual(words,[
            dict(width=9,candidate='Ol',reason='verified'),
            dict(width=37,candidate='Mahum',reason='verified'),
            dict(width=39,candidate=None,reason='no_common_segmentation')])
        self.assertEqual(candidate(rgb),(None,'no_common_segmentation'))
        for _,label,crop,_,_,_ in cases():
            if label['state']!='target':self.assertEqual(word_candidates(crop),[])

    def test_temporal_profile_expansion_keeps_baseline_and_joined_boundary_strict(self):
        from reviewed_target_glyphs import (candidate,coverage,word_candidates,
            temporal_candidate,temporal_coverage,temporal_words,temporal_index,
            target_index,analyze_profiles)
        counts=Counter()
        for i,label,rgb,_,_,_ in cases():
            baseline,expanded=analyze_profiles(*target_name_mask_details(rgb))
            for report,read,cover,words in ((baseline,candidate,coverage,word_candidates),
                    (expanded,temporal_candidate,temporal_coverage,temporal_words)):
                self.assertEqual((report['actual'],report['reason']),read(rgb))
                self.assertEqual(report['coverage'],cover(rgb))
                self.assertEqual(report['words'],words(rgb))
                self.assertIsNone(report['actual'])
            if label['state']!='target':continue
            counts['baseline']+=sum(r['status']=='verified' for w in baseline['coverage']['words'] for r in w['runs'])
            counts['expanded']+=sum(r['status']=='verified' for w in expanded['coverage']['words'] for r in w['runs'])
            self.assertEqual(expanded['words'][1]['candidate'],'Mahum')
            self.assertIsNone(expanded['words'][2]['candidate'])
            if i not in (71,72):
                counts['later_expanded']+=sum(r['status']=='verified' for w in expanded['coverage']['words'] for r in w['runs'])
        self.assertEqual(counts,dict(baseline=116,expanded=131,later_expanded=107))
        for threshold,size in ((160,11),(190,11)):
            old=target_index('target',threshold,10)
            new=temporal_index('target',threshold,10)
            self.assertEqual(sum(len(b) for b in old.values()),10)
            self.assertEqual(sum(len(b) for b in new.values()),size)
            self.assertTrue(all(new[w][bits]==labels for w,b in old.items() for bits,labels in b.items()))
            self.assertTrue(all(len(labels)==1 for b in new.values() for labels in b.values()))

    def test_temporal_expansion_records_are_source_bound_and_isolated(self):
        from reviewed_target_glyphs import temporal_index,target_index
        _,_,_,lo,hi,_=next(c for c in cases() if c[0]==72)
        for t,mask in zip((160,190),(lo,hi)):
            old=target_index('target',t,10)
            new=temporal_index('target',t,10)
            changed=[]
            for label,a,b in [('M',23,30),('m',53,60)]:
                self.assertFalse(lo[:,a-1].any() or lo[:,b].any())
                self.assertTrue(mask[:,a].any() and mask[:,b-1].any())
                bits=np.packbits(mask[6:16,a:b]).tobytes()
                self.assertEqual(new[b-a][bits],{label})
                if bits not in old[b-a]:changed.append(label)
            self.assertEqual(changed,['M'] if t==160 else ['m'])

    def test_trainable_profile_accepts_reviewed_10px_geometry_without_joined_guess(self):
        from target_glyphs import TargetGlyphProfile,prepared_name
        from target_name_geometry import word_candidates
        rgb=next(c[2] for c in cases() if c[0]==71)
        low,high,origin=prepared_name(rgb)
        self.assertEqual(low.shape,(10,95))
        self.assertEqual(origin,(6,9))
        groups={0:[['O',0,7],['l',8,9]],
                1:[['M',14,21],['a',23,28],['h',30,35],
                   ['u',37,42],['m',44,51]]}
        p=TargetGlyphProfile()
        self.assertTrue(p.learn_words(rgb,'Ol Mahum Captain',groups))
        self.assertEqual(p.summary(),dict(shapes=14,conflicts=0,saturated=False))
        self.assertEqual(p.lookup(None,160,9),{})
        self.assertEqual(p.lookup(None,190,12),{})
        self.assertEqual([w['candidate'] for w in word_candidates(rgb,p.lookup)],
                         ['Ol','Mahum',None])
        self.assertEqual(p.read_details(rgb),(None,'no_common_segmentation'))
        for i,label,crop,_,_,_ in cases():
            if label['state']!='target':self.assertIsNone(p.read(crop),i)

    def test_partial_word_training_rejects_wrong_boundaries_atomically(self):
        from target_glyphs import TargetGlyphProfile,prepared_name
        rgb=next(c[2] for c in cases() if c[0]==71)
        valid=[['O',0,7],['l',8,9]]
        invalid=(
            {0:valid,1:[['M',14,21]]},
            {0:[['O',0,6],['l',8,9]]},
            {0:[['A',0,7],['l',8,9]]},
            {3:valid},{True:valid},
        )
        p=TargetGlyphProfile()
        for groups in invalid:
            with self.assertRaises(ValueError):p.learn_words(rgb,'Ol Mahum Captain',groups)
            self.assertEqual(p.shapes,0)
        # A labelled touching group cannot override missing strong boundary.
        captain=[['C',56,61],['a',63,68],['pt',70,79],['a',80,85],['i',87,88],['n',90,95]]
        # First 'a' is at 63:68, joined pt at 70:79 (original 79:88).
        with self.assertRaises(ValueError):p.learn_words(rgb,'Ol Mahum Captain',{0:valid,2:captain})
        self.assertEqual(p.shapes,0)
        self.assertTrue(p.learn_words(rgb,'Ol Mahum Captain',{0:valid}))
        before=p.summary()
        with self.assertRaises(ValueError):p.learn_words(rgb,'Ol Mahum Captain',{0:valid,1:[['M',14,21]]})
        self.assertEqual(p.summary(),before)
        with self.assertRaises(ValueError):p.learn_words(rgb,'Ol Mahum Captain',{0:[['Ol',0,9]]})
        self.assertEqual(p.summary(),before)
        # Real 10px profile must retain strict paired bounds.
        self.assertIsNone(prepared_name(np.pad(np.ones((11,12,3),np.uint8)*255,((1,1),(1,1),(0,0)))))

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
            self.assertEqual(report['distinct_expected_names'],1)
            self.assertEqual(report['expected_name_counts'],{'Ol Mahum Captain':11})
            self.assertEqual(report['conflicting_mask_pair_labels'],0)
            expanded=report['temporal_comparison']
            self.assertEqual(expanded['counts'],report['counts'])
            self.assertIn(dict(state='target',status='verified',count=131),expanded['isolated_run_coverage'])
            self.assertIn(dict(state='target',status='correct',count=21),expanded['word_outcomes'])
            self.assertIn(dict(state='target',status='abstained',count=12),expanded['word_outcomes'])
            self.assertIn(dict(state='target',status='no_common_segmentation',count=11),report['native_reasons'])
            self.assertEqual(sum(r['count'] for r in report['word_outcomes']),33)
            self.assertFalse(any(r['status']=='wrong' for r in report['word_outcomes']))
            self.assertEqual(report['details'][0]['bar_status'],'unsupported_geometry')
            first=next(d for d in report['details'] if d['state']=='target')
            self.assertEqual([w['candidate'] for w in first['word_candidates']],['Ol','Mahum',None])
            self.assertIsNone(first['actual'])
            # A duplicated crop given a conflicting independent label must
            # be reported, never treated as another independent name read.
            # Explicitly create two identical frames with discordant labels.
            duplicate=TargetEvidence()
            rgb=next(c[2] for c in cases() if c[0]==71)
            for second in (0,1):
                self.assertTrue(duplicate.record(f'2026-12-09T10:00:0{second}',rgb,
                    dict(left=0,top=0,width=125,height=18)))
            other=Path(directory)/'conflict.zip'
            duplicate.export(other)
            conflict=replay(other,{'1':dict(state='target',name='Ol Mahum Captain'),
                '2':dict(state='target',name='Other Target')},unexpected,native_only=True)
            self.assertEqual(conflict['distinct_expected_names'],2)
            self.assertEqual(conflict['conflicting_mask_pair_labels'],1)
            self.assertEqual(conflict['distinct_name_mask_pairs'],[dict(state='target',count=1)])
            self.assertEqual(conflict['counts'],dict(target_abstained=2))
            unexpected.assert_not_called()

    def test_bar_witnesses_from_all_original_red_masks_do_not_infer_hp_or_kills(self):
        from target_bar_audit import inspect_bar,REGION,_inspect_with_layout
        from target_name_geometry import name_layout
        raw=zlib.decompress(base64.b64decode(
            'eJzt0ksKgDAMRdFo9r+nLqVLcAEFpSCCzSgfHMg9wwsNb1ARAPjOdhpdbTsyLbyli5h7yRbdMp+u97IttOVuWtz8W8bTtLg5t7z+lxY3z5a2NC1uGXtxAwAA+IMLRjekpA=='))
        self.assertEqual(len(raw),4480)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'2ea0fe26f8134b30a57f4d0413a1373883942e1dca3e136ab19fdfae82e20369')
        outcomes=Counter()
        for k,(i,label,rgb,_,_,red) in enumerate(cases()):
            frame=np.zeros((45,160,3),np.uint8);frame[4:22,19:144]=rgb
            mask=np.unpackbits(np.frombuffer(raw[k*140:(k+1)*140],np.uint8)).reshape(7,160).astype(bool)
            frame[25:32][mask]=(255,0,0)
            report=inspect_bar(frame,REGION)
            self.assertEqual(report,_inspect_with_layout(frame,REGION,name_layout(rgb)[1]))
            outcomes[report['status']]+=1
            if label['state']=='target':
                self.assertEqual(report['status'],'anchored_red_witness' if red else 'no_red_witness')
                self.assertEqual(report.get('columns',0),red)
            else:self.assertEqual(report['status'],'name_unavailable')
            self.assertNotIn('hp',report);self.assertNotIn('kill',report)
        self.assertEqual(outcomes,{'anchored_red_witness':8,'no_red_witness':3,'name_unavailable':21})

    def test_bar_audit_rejects_detached_ink_and_wrong_geometry(self):
        from target_bar_audit import inspect_bar,REGION
        rgb=next(c[2] for c in cases() if c[0]==71)
        frame=np.zeros((45,160,3),np.uint8);frame[4:22,19:144]=rgb
        frame[27:31,6:20]=(255,0,0)
        self.assertEqual(inspect_bar(frame,REGION)['columns'],14)
        for y,x in ((28,14),(27,19)):
            changed=frame.copy();changed[y,x]=0
            self.assertEqual(inspect_bar(changed,REGION)['status'],'inconsistent_red_geometry')
        changed=frame.copy();changed[27:31,30]=(255,0,0)
        self.assertEqual(inspect_bar(changed,REGION)['status'],'inconsistent_red_geometry')
        self.assertEqual(inspect_bar(frame,dict(REGION,left=18))['status'],'unsupported_geometry')
