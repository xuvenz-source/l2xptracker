import threading
import unittest
from unittest.mock import Mock, patch
import numpy as np
from window_focus import Target
from window_capture import RegionFrame
from multi_capture_trial import calibrated_regions, multi_trial


def rect(x=0,y=0,w=10,h=10):
    return dict(left=x,top=y,width=w,height=h)


class MultiCaptureTrialTests(unittest.TestCase):
    def test_exact_binding_and_frame_relative_target_name_not_used(self):
        target = Target(7,42,'Game',800,600,'Class')
        status = dict(binding=['Game','Class',800,600], regions={'level':rect(20,30)},
                      vitals={'frame':rect(0,0,160,80),'bars':{
                          'hp':rect(4,20,100,10),'mp':rect(4,35,100,10)}})
        c = dict(schema=1,enabled=True,title='Game',window_class='Class',
                 width=800,height=600,frame=rect(300,30,180,40),name=rect(5,5,40,10))
        regions = calibrated_regions(target,rect(),status,{'target_calibration':c})
        self.assertEqual(regions, {'chat':rect(),'player':status['vitals']['frame'],
                                  'level':rect(20,30),'target':c['frame']})
        status['binding'][2] = 801
        c['enabled'] = False
        self.assertEqual(calibrated_regions(target,rect(),status,{'target_calibration':c}),
                         {'chat':rect()})

    def test_invalid_calibration_does_not_expand_or_clip(self):
        target = Target(7,42,'Game',800,600,'Class')
        with self.assertRaises(ValueError):
            calibrated_regions(target,rect(799,0),{},None)
        status = dict(binding=['Game','Class',800,600],regions={'level':rect(799,0)})
        with self.assertRaises(ValueError):
            calibrated_regions(target,rect(),status,None)

    def test_one_source_independent_region_counters_and_continuity(self):
        source=Mock()
        source.buffer.closed=False
        source.buffer.report.return_value={}
        a=np.ones((2,2,3),np.uint8)
        source.read.side_effect=[RegionFrame(1,0.,1,{'chat':a,'target':a},0),
                                 RegionFrame(2,.1,2,{'chat':a+1,'target':a},0),
                                 RegionFrame(4,.2,4,{'chat':a,'target':a+1},1)]
        halt=threading.Event()
        now=[0.]
        def wait(_):
            now[0]+=.1
            if now[0]>.25: halt.set()
        factory=Mock(return_value=source)
        regions={'chat':rect(),'target':rect(20,20)}
        with patch('multi_capture_trial.observation_state',return_value='background_obstructed'):
            result=multi_trial(Mock(),Mock(),regions,halt,Mock(),source_factory=factory,
                               clock=lambda:now[0],wait=wait)
        self.assertEqual(source.read.call_count,3)
        factory.assert_called_once()
        source.stop.assert_called_once_with()
        self.assertEqual(result['shared'],dict(fresh_batches=3,superseded=1,continuity_changes=1))
        self.assertEqual(result['region_counts']['chat']['background_obstructed_changed'],1)
        self.assertNotIn('background_obstructed_changed',result['region_counts']['target'])
        self.assertTrue(result['cancelled'])

    def test_optional_target_withheld_and_recovery_not_counted_as_change(self):
        source=Mock();source.buffer.closed=False;source.buffer.report.return_value={}
        a=np.ones((2,2,3),np.uint8)
        source.read.side_effect=[
            RegionFrame(1,0.,1,{'chat':a,'target':a}),
            RegionFrame(2,.1,2,{'chat':a+1},0,frozenset(('target',)),{'target':1}),
            RegionFrame(3,.2,3,{'chat':a+2,'target':a+2},0,frozenset(),{'target':2})]
        halt=threading.Event();now=[0.]
        def wait(_):
            now[0]+=.1
            if now[0]>.25:halt.set()
        with patch('multi_capture_trial.observation_state',return_value='background_obstructed'):
            result=multi_trial(Mock(),Mock(),{'chat':rect(),'target':rect()},
                               halt,Mock(),source_factory=Mock(return_value=source),
                               clock=lambda:now[0],wait=wait)
        self.assertEqual(result['region_counts']['chat']['background_obstructed_changed'],2)
        self.assertEqual(result['region_counts']['target']['region_unavailable'],1)
        self.assertNotIn('background_obstructed_changed',result['region_counts']['target'])
        self.assertIsNone(result['error'])

    def test_region_preview_uses_same_source_and_context(self):
        from native_region_preview import NativeRegionPreview
        source=Mock();source.buffer.closed=False;source.buffer.report.return_value={}
        pixels=np.ones((10,10,3),np.uint8)
        source.read.return_value=RegionFrame(1,0.,1,{'chat':pixels,'target':pixels})
        halt=threading.Event();reader=Mock(return_value='name_candidate')
        regions={'chat':rect(),'target':rect()}
        preview=NativeRegionPreview(regions,{'target':reader},clock=lambda:0.)
        def wait(_):halt.set()
        with patch('multi_capture_trial.observation_state',return_value='background_obstructed'):
            result=multi_trial(Mock(),Mock(),regions,halt,Mock(),
                source_factory=Mock(return_value=source),clock=lambda:0.,wait=wait,
                region_preview=preview)
        source.read.assert_called_once()
        reader.assert_called_once()
        self.assertIs(reader.call_args.args[0],pixels)
        self.assertEqual(result['region_preview']['counts']['target']['background_obstructed_name_candidate'],1)

    def test_missing_region_rejects_batch(self):
        source=Mock()
        source.buffer.report.return_value={}
        source.read.return_value=RegionFrame(1,0.,1,{'chat':np.ones((2,2,3),np.uint8)})
        with patch('multi_capture_trial.observation_state',return_value='focused'):
            result=multi_trial(Mock(),Mock(),{'chat':rect(),'target':rect()},
                               threading.Event(),Mock(),source_factory=Mock(return_value=source))
        self.assertEqual(result['error'],'capture_failed')
        self.assertEqual(result['shared'],{})
        source.stop.assert_called_once_with()


if __name__=='__main__':unittest.main()
