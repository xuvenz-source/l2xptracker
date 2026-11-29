import unittest
from unittest.mock import Mock
from presentation_guard import PresentationGuard


class PresentationGuardTests(unittest.TestCase):
    def test_failure_cooldown_and_recovery(self):
        clock=Mock(return_value=0)
        failure=Mock()
        recovery=Mock()
        guard=PresentationGuard(failure,recovery,clock=clock)
        view=Mock(side_effect=TypeError('bad rate'))
        other=Mock()
        self.assertFalse(guard.run('dashboard',view))
        self.assertFalse(guard.run('dashboard',view))
        self.assertEqual(view.call_count,1)
        failure.assert_called_once()
        self.assertTrue(guard.run('other',other))
        clock.return_value=5
        self.assertFalse(guard.run('dashboard',view))
        self.assertEqual(view.call_count,2)
        failure.assert_called_once()
        view.side_effect=None
        clock.return_value=10
        self.assertTrue(guard.run('dashboard',view))
        recovery.assert_called_once_with('dashboard')
        self.assertTrue(guard.run('dashboard',view))

    def test_arguments_and_new_outage(self):
        clock=Mock(return_value=0)
        failure=Mock()
        recovery=Mock()
        guard=PresentationGuard(failure,recovery,clock=clock)
        view=Mock()
        self.assertTrue(guard.run('chart',view,1,units='xp'))
        view.assert_called_once_with(1,units='xp')
        view.side_effect=RuntimeError('failed')
        self.assertFalse(guard.run('chart',view))
        clock.return_value=5
        view.side_effect=None
        self.assertTrue(guard.run('chart',view))
        view.side_effect=RuntimeError('failed again')
        self.assertFalse(guard.run('chart',view))
        self.assertEqual(failure.call_count,2)

    def test_reporting_failures_do_not_escape_or_break_retry_state(self):
        clock=Mock(return_value=0)
        failure=Mock(side_effect=OSError('log unavailable'))
        recovery=Mock(side_effect=RuntimeError('notification unavailable'))
        guard=PresentationGuard(failure,recovery,clock=clock)
        view=Mock(side_effect=TypeError('bad view'))
        other=Mock()
        self.assertFalse(guard.run('dashboard',view))
        self.assertFalse(guard.run('dashboard',view))
        self.assertEqual(view.call_count,1)
        failure.assert_called_once()
        self.assertTrue(guard.run('other',other))
        clock.return_value=5
        self.assertFalse(guard.run('dashboard',view))
        failure.assert_called_once()
        clock.return_value=10
        view.side_effect=None
        self.assertTrue(guard.run('dashboard',view))
        recovery.assert_called_once_with('dashboard')
        self.assertNotIn('dashboard',guard.retry_at)
        self.assertTrue(guard.run('dashboard',view))
        view.side_effect=RuntimeError('second outage')
        self.assertFalse(guard.run('dashboard',view))
        self.assertEqual(failure.call_count,2)
