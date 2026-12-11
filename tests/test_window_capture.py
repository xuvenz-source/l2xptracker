import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import numpy as np
from window_focus import Target
from window_capture import (FrameGeometry,LatestRegions,WindowCapture,
                            target_geometry,crop_regions,region_slices)


def fixture():
    api=Mock()
    api.usable.return_value=True;api.pid.return_value=42
    api.window_class.return_value='Game'
    api.geometry.return_value=(110,220,100,80)
    api.capture_frame_bounds.return_value=(100,200,120,110)
    target=Target(7,42,'Game',100,80,'Game')
    regions={'chat':dict(left=2,top=3,width=4,height=5),
             'hp':dict(left=20,top=10,width=2,height=2)}
    pixels=np.zeros((110,120,4),np.uint8)
    pixels[23:28,12:16]=[1,2,3,255]
    pixels[30:32,30:32]=[4,5,6,255]
    return api,target,regions,pixels


class FakeCapture:
    def __init__(self,**kwargs):
        self.options=kwargs;self.callbacks={};self.control=Mock()
        self.control.is_finished.return_value=False
    def event(self,handler):
        self.callbacks[handler.__name__]=handler
        return handler
    def start_free_threaded(self):return self.control
    def push(self,pixels,tick):
        self.callbacks['on_frame_arrived'](
            SimpleNamespace(frame_buffer=pixels,timespan=tick),Mock())


class WindowCaptureTests(unittest.TestCase):
    def test_client_offset_and_channel_order_exact_without_full_frame_copy(self):
        api,target,regions,pixels=fixture()
        geometry=target_geometry(api,target)
        self.assertEqual(geometry,FrameGeometry(120,110,10,20,100,80))
        result=crop_regions(pixels,geometry,regions)
        self.assertEqual(result['chat'].shape,(5,4,3))
        self.assertTrue((result['chat']==[3,2,1]).all())
        self.assertTrue((result['hp']==[6,5,4]).all())
        self.assertFalse(result['chat'].flags.writeable)
        pixels[:]=0
        self.assertTrue((result['chat']==[3,2,1]).all())

    def test_invalid_window_identity_and_resize_rejected(self):
        api,target,regions,pixels=fixture()
        api.pid.return_value=43
        self.assertIsNone(target_geometry(api,target))
        api.pid.return_value=42;api.window_class.return_value='Other'
        self.assertIsNone(target_geometry(api,target))
        api.window_class.return_value='Game';api.usable.return_value=False
        self.assertIsNone(target_geometry(api,target))
        api.usable.return_value=True;api.geometry.return_value=(110,220,101,80)
        self.assertIsNone(target_geometry(api,target))

    def test_no_inferred_crop_or_format_conversion(self):
        api,target,regions,pixels=fixture();g=target_geometry(api,target)
        for bad in (pixels[:100],pixels[:,:,:3],pixels.astype(np.float32)):
            with self.assertRaises(ValueError):crop_regions(bad,g,regions)
        with self.assertRaises(ValueError):region_slices(g,{'bad':dict(left=98,top=0,width=3,height=5)})
        with self.assertRaises(ValueError):region_slices(g,{'bad':dict(left=True,top=0,width=3,height=5)})
        api.capture_frame_bounds.return_value=(115,220,120,110)
        self.assertIsNone(target_geometry(api,target))

    def test_latest_buffer_rejects_duplicates_expiry_and_old_generation(self):
        b=LatestRegions();token=b.token()
        self.assertTrue(b.submit({},10,1.,token))
        self.assertEqual(b.read(now=1.25).sequence,1)
        self.assertIsNone(b.read(after=1,now=1.25))
        self.assertIsNone(b.read(now=1.51))
        self.assertFalse(b.submit({},10,2.,token))
        b.invalidate()
        self.assertFalse(b.submit({},11,2.,token))
        self.assertIsNone(b.read(now=2.))
        self.assertTrue(b.submit({},11,2.,b.token()))
        self.assertEqual(b.read(now=2.).sequence,2)
        b.close()
        self.assertIsNone(b.read(now=2.))
        self.assertFalse(b.submit({},12,2.,b.token()))

    def test_older_reader_timestamp_cannot_invalidate_newer_frame(self):
        b=LatestRegions()
        self.assertTrue(b.submit({},10,1.1,b.token()))
        self.assertIsNone(b.read(now=1.))
        self.assertEqual(b.report()['invalidated'],0)
        self.assertEqual(b.read(now=1.2).sequence,1)
        self.assertIsNone(b.read(now=1.7))
        self.assertEqual(b.report()['expired'],1)

    def test_receipt_gap_and_timestamp_regression_break_continuity(self):
        b=LatestRegions()
        self.assertTrue(b.submit({},10,1.,b.token()))
        first=b.read(now=1.)
        self.assertTrue(b.submit({},11,1.6,b.token()))
        second=b.read(now=1.6)
        self.assertGreater(second.generation,first.generation)
        self.assertEqual(b.report()['receipt_gap'],1)
        self.assertFalse(b.submit({},9,1.7,b.token()))
        self.assertIsNone(b.read(now=1.7))
        self.assertEqual(b.report()['timestamp_regression'],1)
        self.assertTrue(b.submit({},12,1.8,b.token()))
        self.assertGreater(b.read(now=1.8).generation,second.generation)
        self.assertIsNone(b.read(after=3,now=2.4))
        self.assertEqual(b.report()['expired'],1)
        self.assertTrue(b.submit({},13,2.5,b.token()))
        self.assertGreater(b.read(now=2.5).generation,second.generation+1)

    def test_capture_uses_exact_handle_and_never_reads_desktop(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture) as session:
            self.assertEqual(session.capture.options,dict(window_hwnd=7,cursor_capture=False))
            capture=session.capture;control=session.control
            capture.push(pixels,1)
            first=session.read()
            self.assertIsNotNone(first)
            self.assertIsNone(session.read(after=first.sequence))
            api.foreground.assert_not_called()
            api.region_clear.assert_not_called()
            capture.push(pixels,2)
            self.assertGreater(session.read().sequence,first.sequence)
        control.stop.assert_called_once_with()
        capture.push(pixels,3)
        self.assertIsNone(session.read())

    def test_minimise_and_restore_requires_new_frame(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture) as session:
            session.capture.push(pixels,1)
            self.assertIsNotNone(session.read())
            api.usable.return_value=False
            self.assertIsNone(session.read())
            api.usable.return_value=True
            self.assertIsNone(session.read())
            session.capture.push(pixels,2)
            self.assertIsNotNone(session.read())
            session.capture.push(np.zeros_like(pixels),3)
            self.assertIsNone(session.read())

    def test_mismatched_frame_and_closed_source_fail_closed(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture) as session:
            session.capture.push(pixels,1)
            self.assertIsNotNone(session.read())
            session.capture.push(pixels[:2],2)
            self.assertIsNone(session.read())
            session.capture.callbacks['on_closed']()
            session.capture.push(pixels,3)
            self.assertIsNone(session.read())

    def test_partial_black_batch_invalidates_continuity_and_counts_reason(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture) as session:
            session.capture.push(pixels,1)
            before=session.read()
            bad=pixels.copy();bad[30:32,30:32]=0
            session.capture.push(bad,2)
            self.assertIsNone(session.read())
            self.assertEqual(session.buffer.report()['black_region'],1)
            session.capture.push(pixels,3)
            self.assertGreater(session.read().generation,before.generation)

    def test_status_failure_and_failed_stop_fail_closed(self):
        api,target,regions,pixels=fixture()
        source=WindowCapture(api,target,regions,factory=FakeCapture).start()
        source.capture.push(pixels,1)
        source.control.is_finished.side_effect=RuntimeError('device lost')
        self.assertIsNone(source.read())
        self.assertEqual(source.error,'source_status_failed')
        control=source.control
        control.stop.side_effect=RuntimeError('stop failed')
        with self.assertRaises(RuntimeError):source.stop()
        self.assertIs(source.control,control)
        self.assertIsNone(source.read())
        control.stop.side_effect=None
        source.stop()
        self.assertIsNone(source.control)

    def test_geometry_checked_again_after_region_copy(self):
        api,target,regions,pixels=fixture()
        with WindowCapture(api,target,regions,factory=FakeCapture) as session:
            api.geometry.side_effect=[(110,220,100,80),(110,220,101,80)]
            session.capture.push(pixels,1)
            self.assertEqual(session.buffer.report()['accepted'],0)


if __name__=='__main__':unittest.main()
