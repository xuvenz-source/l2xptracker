"""Synthetic dashboard presentation parity and retry checks."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from appearance import ProgressRing,RateTrend

class ProgressPresentationTests(unittest.TestCase):
    def ring(self):
        return SimpleNamespace(data=('10','25%','100','1h'),sp=Mock(),eta=Mock(),redraw=Mock())

    def test_progress_labels_do_not_rebuild_ring(self):
        ring=self.ring()
        ProgressRing.update_metrics(ring,'10','25%','200','1h')
        ring.sp.set.assert_called_once_with('Session SP   200')
        ring.eta.set.assert_not_called()
        ring.redraw.assert_not_called()
        ProgressRing.update_metrics(ring,'10','25%','200','45m')
        ring.eta.set.assert_called_once_with('Next level   45m')
        ring.redraw.assert_not_called()
        ProgressRing.update_metrics(ring,'11','1%','200','45m')
        ring.redraw.assert_called_once()
        self.assertEqual(ring.data,('11','1%','200','45m'))
        ProgressRing.update_metrics(ring,'11','1%','200','45m')
        ring.redraw.assert_called_once()
        ring.sp.set.assert_called_once()
        ring.eta.set.assert_called_once()

    def test_progress_failed_label_retries_even_if_values_unchanged(self):
        ring=self.ring()
        ring.sp.set.side_effect=[RuntimeError('Tcl failure'),None]
        with self.assertRaises(RuntimeError):
            ProgressRing.update_metrics(ring,'10','25%','200','45m')
        self.assertTrue(ring._metric_redraw_pending)
        ProgressRing.update_metrics(ring,'10','25%','200','45m')
        self.assertFalse(ring._metric_redraw_pending)
        self.assertEqual(ring.sp.set.call_count,2)
        ring.eta.set.assert_called_once_with('Next level   45m')
        ring.redraw.assert_called_once()

    def test_failed_canvas_retries_with_latest_values(self):
        ring=self.ring()
        ring.redraw.side_effect=[RuntimeError('paint failure'),None]
        with self.assertRaises(RuntimeError):
            ProgressRing.update_metrics(ring,'11','0%','101','1h')
        ProgressRing.update_metrics(ring,'10','25%','100','1h')
        self.assertEqual(ring.data,('10','25%','100','1h'))
        self.assertFalse(ring._metric_redraw_pending)
        self.assertEqual(ring.redraw.call_count,2)

    def test_trend_failed_paint_does_not_duplicate_sample(self):
        trend=SimpleNamespace(key=None,points=[],extended=True,redraw=Mock(side_effect=[RuntimeError('paint failure'),None]))
        with self.assertRaises(RuntimeError):
            RateTrend.sample(trend,'session',30,100,True,20,3,10,2)
        self.assertEqual(len(trend.points),1)
        self.assertTrue(trend._sample_redraw_pending)
        RateTrend.sample(trend,'session',30,100,True,20,3,10,2)
        self.assertEqual(len(trend.points),1)
        self.assertFalse(trend._sample_redraw_pending)
        self.assertEqual(trend.redraw.call_count,2)
        RateTrend.sample(trend,'session',31,100,True,20,3,10,2)
        self.assertEqual(trend.redraw.call_count,2)

    def test_trend_reset_retries_without_reinstating_old_points(self):
        trend=SimpleNamespace(key='old',points=[(30,1,2,3)],extended=False,redraw=Mock(side_effect=[RuntimeError('paint failure'),None]))
        with self.assertRaises(RuntimeError):
            RateTrend.sample(trend,'new',0,0,False)
        self.assertEqual(trend.points,[])
        RateTrend.sample(trend,'new',0,0,False)
        self.assertEqual(trend.points,[])
        self.assertEqual(trend.key,'new')
        self.assertFalse(trend._sample_redraw_pending)
