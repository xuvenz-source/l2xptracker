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
