import unittest
from copy import deepcopy
from unittest.mock import patch
from monster_library import LiveMonsterCounts, sync, counts, assign, accumulate_counts


def xp(ts,amount=100,sp=5):
    return (ts,'xp','You','XP / SP',amount,sp,'fixture')


def context(identifier,name,pair):
    return dict(level=20,normal=True,candidates=[dict(id=identifier,name=name,pairs=[list(pair)])],
                default=dict(id=identifier,name=name))


class LiveMonsterTests(unittest.TestCase):
    def setUp(self):
        self.events=[]
        self.records={}
        self.full={}
        self.timeline=[dict(at='',context=context('a','Wolf',(100,5)))]
        self.live=LiveMonsterCounts()

    def check(self,tracking=True):
        if tracking:sync(self.events,self.full,self.timeline)
        actual=self.live.update(self.events,self.records,self.timeline,tracking)
        self.assertEqual(actual,counts(self.events,self.full))
        self.assertEqual(self.records,self.full)
        return actual

    def test_append_context_changes_and_delayed_ocr(self):
        self.events.extend([xp('2026-01-01T00:01:00'),('t','adena','You','Adena',20,0,'')])
        self.check()
        self.timeline.append(dict(at='2026-01-01T00:02:00',context=context('b','Bear',(200,10))))
        self.events.extend([xp('2026-01-01T00:03:00',200,10),xp('2026-01-01T00:01:30')])
        result,names,unknown=self.check()
        self.assertEqual(dict(result),{'a':2,'b':1})
        self.assertEqual(unknown,0)
        self.assertEqual(self.records['3']['method'],'signature')

    def test_partial_review_and_manual_record_replacement(self):
        self.events.extend([xp('a',None,5),xp('b')])
        self.check()
        self.events[0]=xp('a')
        self.live.invalidate()
        self.check()
        self.assertEqual(self.records['0']['method'],'signature')
        self.records=deepcopy(self.records)
        assign(self.records,self.events,[0],None)
        assign(self.full,self.events,[0],None)
        self.assertEqual(self.check()[2],1)
        self.events.append(xp('c'))
        self.check()
        self.assertEqual(self.records['0']['method'],'manual_unknown')

    def test_tracking_enable_and_new_session(self):
        self.events.extend([xp('a'),xp('b')])
        self.assertEqual(self.check(False)[2],2)
        self.assertEqual(self.check(True)[2],0)
        self.events=[xp('c')]
        self.records={};self.full={}
        self.assertEqual(dict(self.check()[0]),{'a':1})
        self.events.clear()
        self.assertEqual(self.check()[2],0)

    def test_append_only_processes_suffix(self):
        self.events=[xp('a')]*5000
        self.check()
        self.events.append(xp('b'))
        with patch('monster_library.sync',wraps=sync) as classify,patch('monster_library.accumulate_counts',wraps=accumulate_counts) as tally:
            result=self.live.update(self.events,self.records,self.timeline,True)
            self.assertEqual(classify.call_args.args[-1],5000)
            self.assertEqual(tally.call_args.args[-1],5000)
        self.assertEqual(result[0]['a'],5001)
        with patch('monster_library.sync',side_effect=AssertionError('no new events')),patch('monster_library.accumulate_counts',side_effect=AssertionError('no new events')):
            self.assertEqual(self.live.update(self.events,self.records,self.timeline,True),result)
        self.check()

    def test_failure_rebuilds_without_double_counting(self):
        self.events=[xp('a')]
        self.check()
        self.events.append(xp('b'))
        with patch('monster_library.accumulate_counts',side_effect=RuntimeError('fault')):
            with self.assertRaises(RuntimeError):
                self.live.update(self.events,self.records,self.timeline,True)
        self.assertEqual(dict(self.check()[0]),{'a':2})
