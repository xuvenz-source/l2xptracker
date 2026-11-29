import tempfile
import unittest
from pathlib import Path
from instance_lock import InstanceLease

class InstanceLeaseTests(unittest.TestCase):
    def test_contention_and_release(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sessions.sqlite3'
            first,second=InstanceLease(path),InstanceLease(path)
            try:
                self.assertTrue(first.acquire())
                self.assertTrue(first.acquire())
                self.assertFalse(second.acquire())
                first.release()
                self.assertTrue(second.acquire())
            finally:
                first.release()
                second.release()

    def test_independent_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            first=InstanceLease(Path(folder)/'one.sqlite3')
            second=InstanceLease(Path(folder)/'two.sqlite3')
            try:
                self.assertTrue(first.acquire())
                self.assertTrue(second.acquire())
            finally:
                first.release()
                second.release()
