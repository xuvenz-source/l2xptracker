"""Observed loot recipients must never silently become configured members."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from collections import Counter

from party import report, remember_contact, load_party_choices, load_current_party, remember_party, summary_text
from live_statistics import LiveStatistics
from tracker import parse
from review import ReviewQueue


def event(line,ts='2026-12-02T00:01:00'):
    return (ts,*parse(line),line)


class TemporaryPartyTests(unittest.TestCase):
    def test_unknown_item_recipient_and_casefold(self):
        events=[event('Visitor has obtained Silver Nugget.'),event('visitor has obtained 2 Stem.'),
                event('Visitor has obtained 3 Antidote(s) by using sweeper.'),
                event('You have earned 100 Adena.')]
        result=report([dict(events=events,seconds=60,party_members=[])])
        self.assertEqual(result['observed_recipients'],[dict(name='Visitor',items=6,adena=0,configured=False)])
        self.assertIsNone(result['estimated_party'])
        self.assertIn('Temporary loot recipients: 1',summary_text(result))
        self.assertEqual(result['seconds'],0)

    def test_configured_estimates_are_not_expanded(self):
        events=[event('You have earned 100 Adena.'),event('Visitor has obtained 3 Stem.'),
                event('Friend has obtained Stem.'),event('VISITOR has obtained 7 Adena.')]
        result=report([dict(events=events,seconds=60,party_members=['Friend'])])
        self.assertEqual(result['estimated_party'],200)
        self.assertEqual(result['observed_recipients'],[
            dict(name='Friend',items=1,adena=0,configured=True),
            dict(name='Visitor',items=3,adena=7,configured=False)])
        self.assertIsNone(next(r for r in result['rows'] if r['name']=='VISITOR')['estimate'])

    def test_incremental_review_and_reset(self):
        stats=LiveStatistics();events=[];periods=[dict(at='',seconds=0,members=[])]
        queue=ReviewQueue();review=queue.add('t','unclear item',category='item')
        stats.update(events,{}, {},periods)
        self.assertNotIn('observed_recipients',stats.party_report(periods,0))
        queue.approve(review.id,'Guest has obtained Varnish.',parse,events,Counter())
        stats.invalidate();stats.update(events,{}, {},periods)
        self.assertEqual(stats.party_report(periods,10)['observed_recipients'][0]['name'],'Guest')
        stats.update([],{}, {},periods)
        self.assertNotIn('observed_recipients',stats.party_report(periods,0))

    def test_explicit_save_does_not_change_roster(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'prefs.json'
            remember_party(['Friend'],path)
            before=path.read_bytes()
            report([dict(events=[event('Guest has obtained Stem.')],seconds=5,party_members=[])])
            self.assertEqual(path.read_bytes(),before)
            remember_contact('Guest',path)
            self.assertEqual(load_current_party(path),['Friend'])
            self.assertEqual(load_party_choices(path),['Friend','Guest'])
            remember_contact('guest',path)
            self.assertEqual(load_party_choices(path),['Friend','Guest'])

    def test_archive_roundtrip_and_merged_originals(self):
        from history import Archive
        from test_v016 import data
        with tempfile.TemporaryDirectory() as d:
            archive=Archive(Path(d)/'sessions.sqlite3')
            for key,line in [('a','Guest has obtained Stem.'),('b','guest has obtained 3 Antidote(s) by using sweeper.')]:
                payload=data(60,0,0);payload.update(events=[event(line)],party_members=[])
                archive.save(key,key,payload)
            self.assertEqual(archive.summary('a')['party']['observed_recipients'][0]['items'],1)
            merged=archive.merge(['a','b'],'Merged')
            self.assertEqual(archive.summary(merged)['party']['observed_recipients'][0]['items'],4)
