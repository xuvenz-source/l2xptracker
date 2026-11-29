import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from update_ui import UpdateUI

class UpdateMaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.ui=UpdateUI.__new__(UpdateUI)
        self.ui.app=SimpleNamespace(running=False,pending=False,selecting=False,
            closing=False,update_busy=False,archive_backup_lock=threading.Lock(),
            root=Mock())
        self.ui.app.root.grab_current.return_value=None
        self.ui.app.root.winfo_children.return_value=[]

    def test_idle(self):
        self.assertTrue(self.ui.idle())

    def test_maintenance_flags(self):
        for flag in ('restore_busy','calibration_busy'):
            with self.subTest(flag=flag):
                setattr(self.ui.app,flag,True)
                self.assertFalse(self.ui.idle())
                setattr(self.ui.app,flag,False)
                self.assertTrue(self.ui.idle())

    def test_backup_lock(self):
        with self.ui.app.archive_backup_lock:
            self.assertFalse(self.ui.idle())
        self.assertTrue(self.ui.idle())

    def test_install_rechecks_maintenance(self):
        self.ui.app.restore_busy=True
        self.ui.app.save_session=Mock()
        self.ui.begin_install({'version':'test'})
        self.ui.app.save_session.assert_not_called()
        self.assertFalse(self.ui.app.update_busy)
