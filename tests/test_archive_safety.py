import unittest
from types import SimpleNamespace
from archive_safety import restoration_blocker

class RestorationSafetyTests(unittest.TestCase):
    def test_clean_launch(self):
        self.assertIsNone(restoration_blocker(SimpleNamespace(archive=object())))

    def test_busy_states(self):
        for flag in ('running','pending','closing','selecting','update_busy','calibration_busy','restore_busy'):
            with self.subTest(flag=flag):
                self.assertIsNotNone(restoration_blocker(SimpleNamespace(archive=object(),**{flag:True})))

    def test_loaded_session(self):
        self.assertIsNotNone(restoration_blocker(SimpleNamespace(archive=object(),session_id='saved')))

    def test_unavailable_archive(self):
        self.assertIsNotNone(restoration_blocker(SimpleNamespace(archive=None)))

    def test_backup_in_progress(self):
        import threading
        lock=threading.Lock()
        app=SimpleNamespace(archive=object(),archive_backup_lock=lock)
        with lock:
            self.assertIsNotNone(restoration_blocker(app))
        self.assertIsNone(restoration_blocker(app))
