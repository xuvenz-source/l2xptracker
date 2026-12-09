import unittest
from unittest.mock import Mock
import numpy as np
from target_recognition import TargetRecognition
from target_pipeline_replay import evaluate
from test_target_glyphs import image,A,B,gap


def rect(x,y,w,h):return dict(left=x,top=y,width=w,height=h)


class TargetRecognitionTests(unittest.TestCase):
    def setUp(self):
        self.presence=Mock()
        self.glyphs=Mock()
        self.crop=rect(0,0,20,14)
        self.recognizer=TargetRecognition(self.presence,self.glyphs,self.crop)
        self.frame=np.zeros((30,60,3),np.uint8)

    def test_unknown_or_absent_never_runs_name_reader(self):
        for state in ('unknown','no_target','unexpected'):
            self.presence.classify.return_value=state
            result=self.recognizer.recognize(self.frame)
            self.assertIsNone(result['name'])
        self.glyphs.read_details.assert_not_called()

    def test_only_verified_present_candidate_is_accepted(self):
        self.presence.classify.return_value='target'
        for value,expected in ((('Bee','verified'),'Bee'),(('Bee','ambiguous_segmentation'),None),
                               ((None,'geometry'),None),(('No target','verified'),None)):
            self.glyphs.read_details.return_value=value
            self.assertEqual(self.recognizer.recognize(self.frame)['name'],expected)

    def test_exceptions_fail_closed(self):
        self.presence.classify.side_effect=RuntimeError('presence')
        self.assertEqual(self.recognizer.recognize(self.frame)['reason'],'presence_error')
        self.presence.classify.side_effect=None;self.presence.classify.return_value='target'
        self.glyphs.read_details.side_effect=RuntimeError('glyph')
        self.assertEqual(self.recognizer.recognize(self.frame)['reason'],'glyph_error')

    def test_complete_pipeline_holdout_and_geometry_guard(self):
        import hashlib
        crop=image(A,gap(1),B);h,w=crop.shape[:2]
        region=rect(10,5,w,h)
        anchors=[rect(0,0,4,4),rect(50,20,4,4)]
        def sample(i,state,name=None,groups=(),present=True):
            frame=np.zeros((30,60,3),np.uint8)
            if present:
                frame[:4,:4]=20;frame[20:24,50:54]=30
                frame[5:5+h,10:10+w]=crop
            meta=dict(id=i,width=60,height=30,name=region,
                      captured=f'2026-12-08T07:00:{i:02d}',
                      sha256=hashlib.sha256(frame.tobytes()).hexdigest())
            return meta,frame,dict(state=state,name=name,groups=list(groups))
        train=[sample(1,'target','AB',[('A',0,3),('B',4,7)]),sample(2,'no_target',present=False)]
        test=[sample(3,'target','AB'),sample(4,'no_target',present=False),sample(5,'no_target')]
        report=evaluate(train,test,anchors)
        self.assertEqual(report['counts'],dict(target_correct=1,no_target_correct=1,no_target_false_name=1))
        self.assertEqual(report['overlap'],dict(exact_frame=3,exact_name_crop=3,trained_glyph_crop=2,presence_signature=3))
        self.assertEqual(report['unseen_frame_counts'],{})
        self.assertEqual(report['unseen_name_crop_counts'],{})
        self.assertEqual(report['unseen_presence_signature_counts'],{})
        self.assertEqual(report['unseen_trained_glyph_crop_counts'],{'no_target_correct':1})
        self.assertEqual(report['trained_paired_ink_overlap'],2)
        self.assertEqual(report['paired_ink_unavailable'],1)
        self.assertEqual(report['unseen_trained_paired_ink_counts'],{})
        self.assertTrue(report['details'][2]['seen_frame_pixels'])
        self.assertEqual(report['details'][2]['outcome'],'no_target_false_name')
        with self.assertRaises(ValueError):evaluate(train,train,anchors)
        test[0][0]['name']=rect(11,5,w,h)
        with self.assertRaises(ValueError):evaluate(train,test,anchors)


    def test_pipeline_distinguishes_pixel_overlap_from_anchor_reuse(self):
        import hashlib
        crop=image(A,gap(1),B);other=image(B,gap(1),A)
        h,w=crop.shape[:2];region=rect(10,5,w,h)
        anchors=[rect(0,0,4,4),rect(50,20,4,4)]
        def sample(i,pixels,state='target',name='AB',groups=(),anchor=20,background=0):
            frame=np.zeros((30,60,3),np.uint8)
            frame[:4,:4]=anchor;frame[20:24,50:54]=30
            frame[5:5+h,10:10+w]=pixels
            frame[29,59]=background
            meta=dict(id=i,width=60,height=30,name=region,
                      captured=f'2026-12-08T07:00:{i:02d}',
                      sha256=hashlib.sha256(frame.tobytes()).hexdigest())
            return meta,frame,dict(state=state,name=name,groups=list(groups))
        train=[sample(1,crop,groups=[('A',0,3),('B',4,7)])]
        test=[sample(2,crop,background=1),sample(3,other,name='BA'),
              sample(4,crop,anchor=40),sample(5,other,name='BA',anchor=40)]
        report=evaluate(train,test,anchors)
        self.assertEqual(report['overlap'],dict(exact_frame=0,exact_name_crop=2,trained_glyph_crop=2,presence_signature=2))
        self.assertEqual(report['counts'],{'target_correct':2,'target_abstained':2})
        self.assertEqual(report['unseen_frame_counts'],report['counts'])
        self.assertEqual(report['unseen_name_crop_counts'],{'target_correct':1,'target_abstained':1})
        self.assertEqual(report['unseen_presence_signature_counts'],{'target_abstained':2})
        self.assertEqual(report['trained_paired_ink_overlap'],2)
        self.assertEqual(report['paired_ink_unavailable'],0)
        self.assertEqual(report['unseen_trained_paired_ink_counts'],{'target_correct':1,'target_abstained':1})
        self.assertEqual([d['seen_presence_signature'] for d in report['details']],[True,True,False,False])
        self.assertFalse(report['details'][1]['seen_trained_glyph_pixels'])

    def test_anchor_loader_rejects_ambiguous_or_oversize_input(self):
        import tempfile,json
        from pathlib import Path
        from target_pipeline_replay import load_anchors
        anchors=[rect(0,0,4,4),rect(50,20,4,4)]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'anchors.json'
            path.write_text(json.dumps(anchors),encoding='utf-8')
            self.assertEqual(load_anchors(path),anchors)
            for raw in (b'',b' '*16385,b'[{"left":0,"left":2}]',b'[{"width":NaN}]'):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):load_anchors(path)
