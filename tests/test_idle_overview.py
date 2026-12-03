"""Idle overview cadence does not change active processing or forced redraws."""
import unittest
from unittest.mock import Mock,patch
from tracker import App

class IdleOverviewTests(unittest.TestCase):
    def app(self):
        a=App.__new__(App);a.running=False;a.pending=0
        a.present=Mock();a.refresh_live_presentation=Mock()
        return a

    def test_idle_refresh_at_most_twice_per_second(self):
        a=self.app()
        with patch('tracker.time.monotonic',side_effect=[10+i/10 for i in range(10)]):
            for _ in range(10):a.refresh_overview_if_due()
        self.assertEqual(a.present.call_count,2)

    def test_active_and_draining_refresh_every_tick(self):
        a=self.app()
        with patch('tracker.time.monotonic',side_effect=[10,10.1,10.2,10.3]):
            a.running=True
            a.refresh_overview_if_due();a.refresh_overview_if_due()
            a.running=False;a.pending=1
            a.refresh_overview_if_due();a.refresh_overview_if_due()
        self.assertEqual(a.present.call_count,4)

    def test_finished_or_changed_forces_refresh_and_reschedules_idle(self):
        a=self.app()
        with patch('tracker.time.monotonic',side_effect=[10,10.1,10.2,10.8]):
            a.refresh_overview_if_due()
            a.refresh_overview_if_due(force=True)
            a.refresh_overview_if_due()
            a.refresh_overview_if_due()
        self.assertEqual(a.present.call_count,3)
