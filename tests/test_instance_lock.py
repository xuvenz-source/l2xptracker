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

    def test_process_exit_releases_lease(self):
        import subprocess
        import sys
        import queue
        import threading
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sessions.sqlite3'
            script=("import sys,time; from instance_lock import InstanceLease; "
                    "lease=InstanceLease(sys.argv[1]); "
                    "assert lease.acquire(); print('ready',flush=True); time.sleep(60)")
            child=subprocess.Popen([sys.executable,'-c',script,str(path)],
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            lease=InstanceLease(path)
            reader=None
            try:
                ready=queue.Queue()
                reader=threading.Thread(target=lambda:ready.put(child.stdout.readline()),daemon=True)
                reader.start()
                self.assertEqual(ready.get(timeout=10).strip(),'ready')
                self.assertFalse(lease.acquire())
                child.kill()
                child.wait(timeout=10)
                self.assertTrue(lease.acquire())
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)
                if reader is not None and reader.ident is not None:reader.join(timeout=10)
                child.stdout.close()
                child.stderr.close()
                lease.release()
