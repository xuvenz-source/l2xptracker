import queue
import threading
import unittest
from unittest.mock import Mock
from worker_lifecycle import signal_end
from tracker import App


class WorkerLifecycleTests(unittest.TestCase):
    def test_sentinel_follows_buffered_jobs(self):
        jobs=queue.Queue(maxsize=2)
        jobs.put('first')
        self.assertTrue(signal_end(jobs,threading.Event()))
        self.assertEqual(jobs.get_nowait(),'first')
        self.assertIsNone(jobs.get_nowait())

    def test_full_queue_with_dead_reader(self):
        jobs=queue.Queue(maxsize=1)
        jobs.put('buffered')
        exited=threading.Event()
        exited.set()
        self.assertFalse(signal_end(jobs,exited))
        self.assertEqual(jobs.get_nowait(),'buffered')

    def test_worker_failure_signals_completion(self):
        app=App.__new__(App)
        app.halt=threading.Event()
        app.ocr_exited=threading.Event()
        app.inbox=queue.Queue()
        app._worker_loop=Mock(side_effect=RuntimeError('simulated worker failure'))
        app.worker(queue.Queue())
        self.assertTrue(app.halt.is_set())
        self.assertTrue(app.ocr_exited.is_set())
        self.assertEqual(app.inbox.get_nowait()[0],'gap')
        self.assertEqual(app.inbox.get_nowait(),('done','ocr'))
        self.assertTrue(app.inbox.empty())

    def test_normal_worker_completion(self):
        app=App.__new__(App)
        app.inbox=queue.Queue()
        app.ocr_exited=threading.Event()
        jobs=queue.Queue()
        jobs.put(None)
        app.worker(jobs)
        self.assertTrue(app.ocr_exited.is_set())
        self.assertEqual(app.inbox.get_nowait(),('done','ocr'))
        self.assertTrue(app.inbox.empty())
