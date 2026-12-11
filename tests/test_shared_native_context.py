"""Shared native auxiliary obstruction snapshot regression tests."""
import unittest
from unittest.mock import Mock
from window_focus import Windows,Target
from window_capture_test import observation_states

TARGET=Target(7,42,'Game',800,600,'Class')
REGIONS={'player':dict(left=0,top=0,width=40,height=20),
         'level':dict(left=60,top=0,width=20,height=20)}
GEO=(100,200,800,600)


class FakeAPI:
    def __init__(self):
        self.usable=Mock(return_value=True);self.pid=Mock(return_value=42)
        self.geometry=Mock(return_value=GEO);self.foreground=Mock(return_value=9)
        self.scan=Mock(return_value={'player':False,'level':True})
    def regions_clear(self,h,regions):return self.scan(h,regions)


class SharedContextTests(unittest.TestCase):
    def test_one_scan_with_independent_region_results_and_screen_coordinates(self):
        api=FakeAPI()
        self.assertEqual(observation_states(api,TARGET,REGIONS),
                         {'player':'background_obstructed','level':'background_visible'})
        api.scan.assert_called_once_with(7,{'player':dict(left=100,top=200,width=40,height=20),
                                          'level':dict(left=160,top=200,width=20,height=20)})
        self.assertEqual(api.geometry.call_count,2)
        self.assertEqual(api.pid.call_count,2)

    def test_focus_geometry_and_identity_races_withhold_entire_snapshot(self):
        for attr,values in (('foreground',[9,7]),('geometry',[GEO,(101,200,800,600)]),
                            ('pid',[42,43]),('usable',[True,False])):
            with self.subTest(attr=attr):
                api=FakeAPI();getattr(api,attr).side_effect=values
                self.assertEqual(observation_states(api,TARGET,REGIONS),
                                 dict.fromkeys(REGIONS,'uncertain'))

    def test_failed_or_partial_scan_is_uncertain_not_obstructed(self):
        for value in (None,{'player':False},{'player':0,'level':True}):
            api=FakeAPI();api.scan.return_value=value
            self.assertEqual(observation_states(api,TARGET,REGIONS),
                             dict.fromkeys(REGIONS,'uncertain'))

    def test_focused_overlap_remains_uncertain(self):
        api=FakeAPI();api.foreground.return_value=7
        self.assertEqual(observation_states(api,TARGET,REGIONS),
                         {'player':'uncertain','level':'focused'})

    def test_custom_context_preserves_per_region_contract(self):
        api=FakeAPI();context=Mock(side_effect=['focused',RuntimeError()])
        self.assertEqual(observation_states(api,TARGET,REGIONS,context=context),
                         {'player':'focused','level':'uncertain'})
        api.scan.assert_not_called()

    def test_one_native_traversal_and_cloaked_windows(self):
        api=Windows.__new__(Windows);api.u=Mock();api.usable=Mock(return_value=True)
        api.u.GetWindow.side_effect=lambda h,kind:{7:8,8:9,9:0}[h]
        def bounds(h,p):
            p._obj.left=100;p._obj.top=200;p._obj.right=140;p._obj.bottom=220
            return 1
        def dwm(h,kind,p,size):
            p._obj.value=int(h==8);return 0
        api.u.GetWindowRect.side_effect=bounds;api.dwm=dwm
        rects={'player':dict(left=100,top=200,width=40,height=20),
               'level':dict(left=160,top=200,width=20,height=20)}
        self.assertEqual(api.regions_clear(7,rects),{'player':False,'level':True})
        self.assertEqual(api.u.GetWindow.call_count,3)
        self.assertEqual(api.u.GetWindowRect.call_count,1)

    def test_native_scan_cycle_or_rect_failure_is_not_partial_success(self):
        api=Windows.__new__(Windows);api.u=Mock();api.dwm=None
        api.usable=Mock(return_value=True)
        api.u.GetWindow.side_effect=lambda h,kind:{7:8,8:8}[h]
        api.u.GetWindowRect.return_value=1
        self.assertIsNone(api.regions_clear(7,REGIONS))
        api.u.GetWindow.side_effect=lambda h,kind:{7:8,8:0}[h]
        api.u.GetWindowRect.return_value=0
        self.assertIsNone(api.regions_clear(7,REGIONS))


if __name__=='__main__':unittest.main()
