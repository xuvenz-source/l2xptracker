import tempfile,unittest,json
from pathlib import Path
import numpy as np
from target_evidence import TargetEvidence,read_evidence
from target_labels import label_template,validated_labels,load_labels,prepare_review
from target_glyph_replay import evaluate
from test_target_glyphs import image,A,B,gap


def sample(tmp,name,crop,second):
    e=TargetEvidence()
    h,w=crop.shape[:2]
    e.record(f'2026-12-08T07:00:{second:02d}',crop,
             dict(left=0,top=0,width=w,height=h))
    path=Path(tmp)/name;e.export(path)
    return read_evidence(path)


class TargetLabelsTests(unittest.TestCase):
    def test_blank_template_and_capture_bound_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples=sample(tmp,'a.zip',image(A,gap(1),B),1)
            doc=label_template(samples)
            self.assertEqual(validated_labels(samples,doc),[])
            doc['labels']['1'].update(state='target',name='AB',groups=[['A',0,3],['B',4,7]])
            self.assertEqual(len(validated_labels(samples,doc)),1)
            other=sample(tmp,'b.zip',image(B,gap(1),A),2)
            with self.assertRaises(ValueError):validated_labels(other,doc)
            doc['labels']['1']['identity']='0'*64
            with self.assertRaises(ValueError):validated_labels(samples,doc)

    def test_review_directory_never_overwrites_and_no_guessed_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples=sample(tmp,'a.zip',image(A,gap(1),B),1)
            directory=Path(tmp)/'review'
            prepare_review(samples,directory)
            self.assertTrue((directory/'sample-000001.png').is_file())
            self.assertEqual(load_labels(samples,directory/'labels.json'),[])
            with self.assertRaises(FileExistsError):prepare_review(samples,directory)
            (directory/'labels.json').write_text('{"schema":1,"schema":1}')
            with self.assertRaises(ValueError):load_labels(samples,directory/'labels.json')

    def test_replay_new_spelling_and_reject_reexported_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            train=sample(tmp,'a.zip',image(A,gap(1),B),1)
            test=sample(tmp,'b.zip',image(B,gap(1),A),2)
            a=label_template(train);a['labels']['1'].update(state='target',name='AB',groups=[['A',0,3],['B',4,7]])
            b=label_template(test);b['labels']['1'].update(state='target',name='BA')
            training=validated_labels(train,a);evaluation=validated_labels(test,b)
            result=evaluate(training,evaluation)
            self.assertEqual(result['counts'],{'target_correct':1})
            self.assertEqual(result['unseen_name_crop_counts'],{'target_correct':1})
            self.assertEqual(result['exact_name_crop_overlap'],0)
            with self.assertRaises(ValueError):evaluate(training,training)

    def test_non_target_labels_cannot_teach_glyphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples=sample(tmp,'a.zip',image(A,gap(1),B),1)
            doc=label_template(samples)
            doc['labels']['1'].update(state='no_target',name='AB')
            with self.assertRaises(ValueError):validated_labels(samples,doc)

    def test_native_and_reference_results_remain_independent(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            train=sample(tmp,'a.zip',image(A,gap(1),B),1)
            test=sample(tmp,'b.zip',image(B,gap(1),A),2)
            a=label_template(train);a['labels']['1'].update(state='target',name='AB',groups=[['A',0,3],['B',4,7]])
            b=label_template(test);b['labels']['1'].update(state='target',name='BA')
            training=validated_labels(train,a);evaluation=validated_labels(test,b)
            result=evaluate(training,evaluation,reference=Mock(return_value='AB'))
            self.assertEqual(result['counts'],{'target_correct':1})
            self.assertEqual(result['comparison']['reference_counts'],{'target_wrong':1})
            self.assertEqual(result['comparison']['agreement'],{'disagree':1})
            failed=evaluate(training,evaluation,reference=Mock(side_effect=RuntimeError('OCR')))
            self.assertEqual(failed['counts'],{'target_correct':1})
            self.assertEqual(failed['comparison']['agreement'],{'reference_error':1})


    def test_reviewed_word_selection_roundtrip_and_training_dispatch(self):
        from test_target_06355_0902_masks import cases
        from target_glyphs import TargetGlyphProfile
        from target_labels import train_label,review_image
        from target_name_geometry import word_candidates
        rgb=next(c[2] for c in cases() if c[0]==71)
        groups={'0':[['O',0,7],['l',8,9]],
                '1':[['M',14,21],['a',23,28],['h',30,35],['u',37,42],['m',44,51]]}
        with tempfile.TemporaryDirectory() as tmp:
            train=sample(tmp,'a.zip',rgb,1)
            test=sample(tmp,'b.zip',rgb,2)
            doc=label_template(train)
            doc['labels']['1'].update(state='target',name='Ol Mahum Captain',word_groups=groups)
            path=Path(tmp)/'labels.json'
            path.write_text(json.dumps(doc),encoding='utf-8')
            training=load_labels(train,path)
            label=training[0][2]
            profile=TargetGlyphProfile()
            self.assertTrue(train_label(profile,rgb,label))
            self.assertEqual([w['candidate'] for w in word_candidates(rgb,profile.lookup)],['Ol','Mahum',None])
            evaluation_doc=label_template(test)
            evaluation_doc['labels']['1'].update(state='target',name='Ol Mahum Captain')
            result=evaluate(training,validated_labels(test,evaluation_doc))
            self.assertEqual(result['word_trained_samples'],1)
            self.assertEqual(result['counts'],{'target_abstained':1})
            self.assertEqual(result['exact_name_crop_overlap'],1)
            review=review_image(*train[0])
            self.assertGreater(review.height,300)

    def test_invalid_word_selection_and_bounded_label_reader(self):
        from test_target_06355_0902_masks import cases
        from target_labels import read_label_document
        rgb=next(c[2] for c in cases() if c[0]==71)
        with tempfile.TemporaryDirectory() as tmp:
            train=sample(tmp,'a.zip',rgb,1)
            for selection in ({'00':[['O',0,7]]},{'0':[['Ol',0,9]]},
                              {'1':[['M',14,21]]},{'3':[['O',0,7]]}):
                doc=label_template(train)
                doc['labels']['1'].update(state='target',name='Ol Mahum Captain',word_groups=selection)
                with self.assertRaises(ValueError):validated_labels(train,doc)
            doc=label_template(train)
            doc['labels']['1'].update(state='target',name='Ol Mahum Captain',
                groups=[['O',0,7]],word_groups={'0':[['O',0,7],['l',8,9]]})
            with self.assertRaises(ValueError):validated_labels(train,doc)
            path=Path(tmp)/'bad.json'
            for raw in (b'{"labels":{"1":{},"1":{}}}',b' '*(256*1024+1)):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):read_label_document(path)


    def test_replay_counts_normalized_ink_overlap_separately_from_rgb(self):
        from target_glyph_replay import paired_ink_identity
        original=image(A,gap(1),B)
        recoloured=original.copy()
        recoloured[recoloured==0]=25
        shifted=np.pad(original,((1,0),(0,1),(0,0)))
        other=image(B,gap(1),A)
        blank=np.zeros_like(original)
        self.assertEqual(paired_ink_identity(original),paired_ink_identity(recoloured))
        self.assertEqual(paired_ink_identity(original),paired_ink_identity(shifted))
        self.assertNotEqual(paired_ink_identity(original),paired_ink_identity(other))
        self.assertIsNone(paired_ink_identity(blank))
        with tempfile.TemporaryDirectory() as tmp:
            training=sample(tmp,'training.zip',original,1)
            doc=label_template(training)
            doc['labels']['1'].update(state='target',name='AB',groups=[['A',0,3],['B',4,7]])
            evaluation=[]
            for i,(rgb,state,name) in enumerate(((recoloured,'target','AB'),(shifted,'target','AB'),
                                                  (other,'target','BA'),(blank,'no_target',None)),2):
                samples=sample(tmp,f'test-{i}.zip',rgb,i)
                labels=label_template(samples)
                labels['labels']['1'].update(state=state,name=name)
                evaluation.extend(validated_labels(samples,labels))
            result=evaluate(validated_labels(training,doc),evaluation)
            self.assertEqual(result['exact_name_crop_overlap'],0)
            self.assertEqual(result['exact_paired_ink_overlap'],2)
            self.assertEqual(result['paired_ink_unavailable'],1)
            self.assertEqual(result['unseen_paired_ink_counts'],{'target_correct':1})
            self.assertEqual(result['counts'],{'target_correct':3,'no_target_abstained':1})
            self.assertEqual([d['seen_paired_ink'] for d in result['details']],[True,True,False,None])
