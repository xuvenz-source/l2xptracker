import unittest
from unittest.mock import Mock
import numpy as np
from target_calibration import (validate_calibration, guarded_target_capture,
    target_draft,calibration_from_draft,preserve_calibration)
from window_focus import Target
from settings import validate


def calibration():
    return dict(schema=1,enabled=True,title='Lineage II',window_class='Game',
                width=800,height=600,frame=dict(left=50,top=30,width=160,height=40),
                name=dict(left=4,top=3,width=120,height=14))


class TargetCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.c=calibration()
        self.target=Target(10,20,'Lineage II',800,600,'Game')
        self.api=Mock()
        self.api.title.return_value='Lineage II'
        self.api.window_class.return_value='Game'
        self.api.usable.return_value=True
        self.api.pid.return_value=20
        self.api.foreground.return_value=10
        self.api.geometry.return_value=(100,200,800,600)
        self.api.region_clear.return_value=True
        self.desktop=dict(left=0,top=0,width=1920,height=1080)
        self.pixels=np.zeros((40,160,3),np.uint8)
        self.grab=Mock(return_value=self.pixels)
        self.revision=Mock(return_value=('session',10,20,1))

    def capture(self):
        return guarded_target_capture(self.api,self.target,self.c,self.desktop,self.grab,self.revision)

    def test_detached_and_strict_geometry(self):
        valid=validate_calibration(self.c)
        valid['name']['left']=9
        self.assertEqual(self.c['name']['left'],4)
        for key,value in [('left',-1),('width',157),('height',True),('height',33)]:
            c=calibration();c['name'][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                validate_calibration(c)

    def test_settings_optional_and_binding_checked(self):
        settings=dict(schema=1,title='Lineage II',window_class='Game',width=800,height=600,
                      pitch=13,region=dict(left=0,top=400,width=300,height=100))
        self.assertNotIn('target_calibration',validate(settings))
        settings['target_calibration']=self.c
        self.assertEqual(validate(settings)['target_calibration'],self.c)
        settings['target_calibration']['width']=900
        self.assertNotIn('target_calibration',validate(settings))
        settings['target_calibration']={'schema':99}
        self.assertNotIn('target_calibration',validate(settings))
        self.assertEqual(validate(settings)['region'],settings['region'])

    def test_client_translation_and_owned_pixels(self):
        frame=self.capture()
        self.grab.assert_called_once_with(dict(left=150,top=230,width=160,height=40))
        self.assertIsNotNone(frame)
        self.pixels.fill(255)
        self.assertEqual(int(frame.sum()),0)

    def test_disabled_binding_and_preflight_fail_before_grab(self):
        for field,value in [('enabled',False),('width',801),('window_class','Other')]:
            self.c=calibration();self.c[field]=value
            self.assertIsNone(self.capture())
        self.c=calibration()
        for mock,value,restore in [(self.api.foreground,99,10),(self.api.pid,21,20),
            (self.api.region_clear,False,True),(self.api.title,'Other','Lineage II'),
            (self.revision,None,('session',10,20,1))]:
            mock.return_value=value
            self.assertIsNone(self.capture())
            mock.return_value=restore
        self.grab.assert_not_called()

    def test_postflight_geometry_focus_cover_and_revision(self):
        for mock,value,restore in [(self.api.geometry,(101,200,800,600),(100,200,800,600)),
            (self.api.foreground,99,10),(self.api.region_clear,False,True),
            (self.revision,('session',10,20,2),('session',10,20,1))]:
            def grab(_):
                mock.return_value=value
                return self.pixels
            self.grab.side_effect=grab
            self.assertIsNone(self.capture())
            mock.return_value=restore

    def test_off_desktop_and_invalid_pixels_and_capture_failure(self):
        self.desktop['width']=200
        self.assertIsNone(self.capture())
        self.grab.assert_not_called()
        self.desktop['width']=1920
        for pixels in (None,self.pixels[:1],self.pixels.astype(float)):
            self.grab.return_value=pixels
            self.assertIsNone(self.capture())
        self.grab.side_effect=RuntimeError('capture lost')
        self.assertIsNone(self.capture())

    def test_editor_geometry_roundtrip_and_binding_change(self):
        draft=target_draft(self.target,self.c)
        self.assertEqual(draft['target_name']['left'],54)
        self.assertEqual(draft['target_name']['top'],33)
        self.assertEqual(calibration_from_draft(self.target,draft),self.c)
        self.assertEqual(target_draft(Target(1,2,'Other',800,600,'Game'),self.c),{})
        draft['target_name']['left']=49
        with self.assertRaises(ValueError):calibration_from_draft(self.target,draft)
        draft.pop('target_name')
        with self.assertRaises(ValueError):calibration_from_draft(self.target,draft)
        self.assertIsNone(calibration_from_draft(self.target,{}))

    def test_ordinary_settings_save_preserves_only_matching_target_geometry(self):
        binding=dict(title='Lineage II',window_class='Game',width=800,height=600)
        saved=preserve_calibration(binding,{'target_calibration':self.c})
        self.assertEqual(saved['target_calibration'],self.c)
        saved['target_calibration']['name']['left']=10
        self.assertEqual(self.c['name']['left'],4)
        changed=dict(binding,width=900)
        self.assertEqual(preserve_calibration(changed,saved),changed)
        self.assertEqual(preserve_calibration(binding,{'target_calibration':{}}),binding)
