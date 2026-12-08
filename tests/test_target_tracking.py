import unittest
from unittest.mock import Mock,patch
import numpy as np
from target_tracking import (clean_target,read_target_name,name_crop,TargetTimeline,
                             validate_tracking,canonical)

def t(second):return f'2026-12-08T07:00:{second:06.3f}'

class TargetTrackingTests(unittest.TestCase):
    def test_reader_requires_two_agreeing_usable_votes_and_owns_crop(self):
        rgb=np.zeros((22,120,3),np.uint8)
        rgb[8:12,20:80]=255
        crop=name_crop(rgb,dict(left=10,top=4,width=80,height=14))
        self.assertIsNotNone(crop)
        crop[0,0]=100;self.assertEqual(rgb[4,10,0],0)
        ocr=Mock(side_effect=['Bloody Bee\n','Bloody Bee'])
        self.assertEqual(read_target_name(crop,ocr), 'Bloody Bee')
        self.assertEqual(ocr.call_count,2)
        self.assertEqual(ocr.call_args.kwargs['config'],'--psm 7')
        self.assertIsNone(read_target_name(crop,Mock(side_effect=['Bloody Bee','Bloody Roe'])))
        crop[0,1]=255
        bad=Mock()
        self.assertIsNone(read_target_name(crop,bad));bad.assert_not_called()
        self.assertIsNone(name_crop(rgb,dict(left=-1,top=0,width=50,height=12)))
        self.assertIsNone(clean_target('Bloody\nBee'))
        self.assertIsNone(clean_target('No target'))
        self.assertEqual(clean_target("  Bloody   Bee "), 'Bloody Bee')

    def test_confirmation_no_backdating_and_breaks_on_gaps_changes_and_revisions(self):
        m=TargetTimeline()
        self.assertFalse(m.observe(('session',1),t(0),'Bloody Bee'))
        self.assertTrue(m.observe(('session',1),t(1),'Bloody Bee'))
        self.assertTrue(m.observe(('session',1),t(2),'Bloody Bee'))
        self.assertFalse(m.observe(('session',1),t(3),None))
        self.assertFalse(m.observe(('session',1),t(4),'Bloody Bee'))
        self.assertTrue(m.observe(('session',1),t(5),'Bloody Bee'))
        self.assertFalse(m.observe(('session',1),t(9),'Bloody Bee'))
        self.assertTrue(m.observe(('session',1),t(10),'Bloody Bee'))
        self.assertFalse(m.observe(('session',2),t(11),'Bloody Bee'))
        self.assertTrue(m.observe(('session',2),t(12),'Bloody Bee'))
        self.assertFalse(m.observe(('session',2),t(13),'Other'))
        self.assertTrue(m.observe(('session',2),t(14),'Other'))
        self.assertEqual([(x['start'],x['end'],x['name']) for x in m.snapshot()],
                         [(canonical(t(a)),canonical(t(b)),n) for a,b,n in ((1,2,'Bloody Bee'),(5,5,'Bloody Bee'),(10,10,'Bloody Bee'),(12,12,'Bloody Bee'),(14,14,'Other'))])
        self.assertFalse(m.observe(('session',2),t(14),'Other'))
        self.assertFalse(m.observe(('session',2),t(13),'Other'))
        self.assertFalse(m.observe(('session',2),t(15),'Other'))
        self.assertTrue(m.observe(('session',2),t(16),'Other'))

    def test_archive_is_detached_and_strict_and_limit_is_explicit(self):
        m=TargetTimeline()
        with patch('target_tracking.MAX_SPANS',1):
            m.observe(1,t(0),'Bee');m.observe(1,t(1),'Bee')
            m.observe(1,t(2),'Ant')
            self.assertFalse(m.observe(1,t(3),'Ant'))
            self.assertTrue(m.saturated)
            data=m.archive_data()
            self.assertEqual(validate_tracking(data),data)
        data['spans'][0]['name']='Edited'
        self.assertEqual(m.snapshot()[0]['name'],'Bee')
        with self.assertRaises(ValueError):validate_tracking(dict(schema=True,spans=[],saturated=False))
        with self.assertRaises(ValueError):validate_tracking(dict(schema=1,spans=[m.snapshot()[0]]*2,saturated=False))
        self.assertIsNone(validate_tracking(None))
