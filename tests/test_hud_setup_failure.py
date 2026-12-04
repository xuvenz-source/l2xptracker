"""Main tracker stays available if optional overlay construction fails."""
import unittest
from unittest.mock import Mock,patch
from tracker import App

class HudSetupFailureTests(unittest.TestCase):
    def make_app(self):
        app=App.__new__(App)
        app.hud=Mock()
        app.hud_enabled=Mock()
        app.status=Mock()
        return app

    def test_successful_cleanup_disables_only_optional_hud(self):
        app=self.make_app();hud=app.hud
        app.disable_failed_hud_setup(RuntimeError('layout error'))
        hud.close.assert_called_once()
        self.assertIsNone(app.hud)
        self.assertIsNone(getattr(app,'_failed_hud_setup',None))
        app.hud_enabled.set.assert_called_once_with(False)
        app.status.set.assert_called_once_with('HUD layout unavailable: layout error')
        app.retry_failed_hud_setup_cleanup()
        hud.close.assert_called_once()

    def test_failed_cleanup_retains_owner_and_original_setup_error(self):
        app=self.make_app();hud=app.hud
        hud.close.side_effect=[RuntimeError('cleanup error'),RuntimeError('retry error'),None]
        with patch('tracker.diagnostic') as log:
            app.disable_failed_hud_setup(RuntimeError('layout error'))
            self.assertIsNone(app.hud)
            self.assertIs(app._failed_hud_setup,hud)
            app.status.set.assert_called_once_with('HUD layout unavailable: layout error')
            app.retry_failed_hud_setup_cleanup()
            self.assertIs(app._failed_hud_setup,hud)
            app.retry_failed_hud_setup_cleanup()
            self.assertIsNone(app._failed_hud_setup)
            app.retry_failed_hud_setup_cleanup()
        self.assertEqual(hud.close.call_count,3)
        self.assertEqual(log.call_count,2)

    def test_runtime_retirement_retains_failed_owner_for_shutdown_retry(self):
        app=self.make_app();hud=app.hud
        hud.close.side_effect=[RuntimeError('native cleanup'),None]
        with patch('tracker.diagnostic'):
            app.retire_failed_hud()
            self.assertIsNone(app.hud)
            self.assertIs(app._failed_hud_setup,hud)
            app.retire_failed_hud()
            self.assertIs(app._failed_hud_setup,hud)
            app.retry_failed_hud_setup_cleanup()
        self.assertIsNone(app._failed_hud_setup)
        self.assertEqual(hud.close.call_count,2)
