import unittest
import numpy as np
from capture_parity import compare_bracket,ParityAudit
from window_capture import RegionFrame


def frame(seq,received,*,generation=0,pixels=None):
    if pixels is None:pixels=np.full((2,3,3),40,np.uint8)
    return RegionFrame(seq,received,seq,{'test':pixels},generation)


class CaptureParityTests(unittest.TestCase):
    def test_exact_and_channel_difference_metrics(self):
        a=frame(1,1.);b=frame(2,1.1);desktop=a.crops['test'].copy()
        audit=ParityAudit()
        times=dict(desktop_started=1.02,desktop_finished=1.04)
        self.assertEqual(audit.observe(a,desktop,b,'test',**times),'exact')
        desktop[0,0,1]=50
        self.assertEqual(audit.observe(a,desktop,b,'test',**times),'different')
        r=audit.report()
        self.assertEqual(r['compared_pixels'],12)
        self.assertEqual(r['different_pixels'],1)
        self.assertEqual(r['maximum_channel_delta'],10)
        self.assertAlmostEqual(r['mean_absolute_channel_delta'],10/36)

    def test_invalid_comparisons_are_not_counted_as_pixel_differences(self):
        a=frame(1,1.);d=a.crops['test']
        audit=ParityAudit();times=dict(desktop_started=1.02,desktop_finished=1.04)
        cases=((None,'missing_frame'),(frame(2,1.1,generation=1),'continuity_changed'),
               (frame(1,1.1),'not_distinct'),(frame(2,1.03),'not_bracketed'),
               (frame(2,1.4),'bracket_too_wide'),
               (frame(2,1.1,pixels=np.zeros_like(d)),'changing_window_crop'),
               (frame(2,1.1,pixels=d[:1]),'geometry_mismatch'))
        for b,reason in cases:
            self.assertEqual(audit.observe(a,d,b,'test',**times),reason)
        self.assertEqual(audit.report()['compared_pixels'],0)
        self.assertIsNone(audit.report()['maximum_channel_delta'])
        self.assertIsNone(audit.report()['mean_absolute_channel_delta'])

    def test_format_and_nonfinite_time_rejected(self):
        a=frame(1,1.);b=frame(2,1.1)
        self.assertEqual(compare_bracket(a,a.crops['test'].astype(float),b,'test',
             desktop_started=1.02,desktop_finished=1.04)[0],'invalid_format')
        self.assertEqual(compare_bracket(a,a.crops['test'],b,'test',
             desktop_started=float('nan'),desktop_finished=1.04)[0],'not_bracketed')


if __name__=='__main__':unittest.main()
