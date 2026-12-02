"""Idle party reporting and capture-job fault isolation."""
import queue
import unittest
from unittest.mock import Mock,patch
import numpy as np
from tracker import App,parse
from chat_style import CUSTOM_COLOURS
from live_statistics import LiveStatistics

def event(line):
    return ('t',*parse(line),line)

class OfflineEfficiencyTests(unittest.TestCase):
    def make_app(self):
        app=App.__new__(App)
        app.events=[event('Guest has obtained Stem.')]
        app.active_seconds=10
        app.party_periods=[dict(at='',seconds=0,members=[])]
        app.party_members=[]
        return app

    def test_observed_only_party_report_is_timer_independent(self):
        app=self.make_app()
        report=app.current_party_report()
        self.assertEqual(report['observed_recipients'][0]['items'],1)
        with patch.object(app,'session_statistics',side_effect=AssertionError('idle report rebuild')):
            app.active_seconds=500
            self.assertIs(app.current_party_report(),report)
        app.events.append(event('Guest has obtained 2 Stem.'))
        self.assertEqual(app.current_party_report()['observed_recipients'][0]['items'],3)

    def test_configured_party_still_updates_duration(self):
        app=self.make_app()
        app.party_periods[0]['members']=['Guest']
        app.events.append(event('You have earned 100 Adena.'))
        first=app.current_party_report()
        self.assertEqual(first['seconds'],10)
        app.active_seconds=20
        second=app.current_party_report()
        self.assertEqual(second['seconds'],20)
        self.assertEqual(second['estimated_party'],200)
        app.party_periods[0]['members']=[]
        self.assertIsNone(app.current_party_report()['estimated_party'])

    def test_configured_failed_job_keeps_next_capture(self):
        app=App.__new__(App);app.inbox=queue.Queue()
        app.session_colours=CUSTOM_COLOURS
        jobs=queue.Queue()
        for _ in range(2):jobs.put(('t',np.zeros((1,17,100,3),np.uint8)))
        jobs.put(None)
        with patch('tracker.configured_ocr_rows',side_effect=[RuntimeError('fixture'),[('line','You have earned 50 Adena.')]]):
            app.worker(jobs)
        results=list(app.inbox.queue)
        self.assertEqual([k for k,_ in results],['gap','line','done'])
        self.assertEqual(results[1][1],('t','You have earned 50 Adena.'))

    def test_legacy_batching_still_groups_compatible_rows(self):
        app=App.__new__(App);app.inbox=queue.Queue();app.session_colours=None
        jobs=queue.Queue()
        for pitch in (17,17,19):
            jobs.put(('t',np.zeros((1,pitch,100,3),np.uint8)))
        jobs.put(None)
        shapes=[]
        def recognize(rows):
            shapes.append(rows.shape)
            return [('line','You have earned 50 Adena.') for _ in rows]
        with patch('tracker.ocr_rows',side_effect=recognize):
            app.worker(jobs)
        self.assertEqual(shapes,[(2,17,100,3),(1,19,100,3)])
        self.assertEqual([k for k,_ in app.inbox.queue],['line','line','line','done'])
