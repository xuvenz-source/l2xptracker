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
        with self.assertRaises(ValueError):evaluate(train,train,anchors)
        test[0][0]['name']=rect(11,5,w,h)
        with self.assertRaises(ValueError):evaluate(train,test,anchors)
