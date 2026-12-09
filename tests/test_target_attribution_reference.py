"""Deterministic offline reference for temporal reward association.

Generated traces test policy boundaries, never actual kill or OCR accuracy.
The reference uses direct linear scans rather than production bisect indexes.
"""
import random,unittest
from collections import Counter
from datetime import datetime,timedelta
from target_history import session_targets

BASE=datetime(2026,12,9,12)

def stamp(ms):
    return (BASE+timedelta(milliseconds=ms)).isoformat(timespec='microseconds')

def event(ms,kind='xp',who='You',q=1,sp=None,item='Thread'):
    return (stamp(ms) if ms is not None else 'bad',kind,who,item,q,sp,'')

def reference(data):
    spans=data['target_tracking']['spans']
    def time(e):
        return datetime.fromisoformat(e[0]) if e[0]!='bad' else None
    def active(t):
        if t is None:return None
        for index,span in enumerate(spans):
            if datetime.fromisoformat(span['start'])<t<datetime.fromisoformat(span['end']):
                return index
        return None
    def eligible(e):
        if e[2].casefold()!='you':return False
        if e[1]=='xp':return e[4] is not None or e[5] is not None
        return e[1] in ('adena','item') and type(e[4]) is int and e[4]>0
    anchors=[time(e) for e in data['events'] if eligible(e) and e[1]=='xp']
    result=[]
    for index,e in enumerate(data['events']):
        if not eligible(e):continue
        t=time(e);here=active(t);target=None;source='unattributed'
        reason='invalid_timestamp' if t is None else 'outside_interval'
        if here is not None:
            if e[1]=='xp':
                target=spans[here]['name'];source='target_associated_xp'
            elif None in anchors:reason='untimed_xp'
            else:
                nearby=[a for a in anchors if abs(a-t)<=timedelta(seconds=2)]
                if not nearby:reason='no_nearby_xp'
                elif len(nearby)>1:reason='competing_xp'
                elif nearby[0]>=t:reason='nonpreceding_xp'
                elif active(nearby[0])!=here:reason='different_interval'
                else:target=spans[here]['name'];source='target_associated_loot'
        result.append(dict(index=index,kind=e[1],target=target,source=source,
                           reason=reason if target is None else None))
    return result

class AttributionReferenceTests(unittest.TestCase):
    def test_randomized_linear_reference_and_conservation(self):
        rng=random.Random(6356)
        spans=[dict(start=stamp(a),end=stamp(b),name=n) for a,b,n in
               [(1000,5000,'Bee'),(6000,9000,'Ant'),(10000,15000,'Bee')]]
        for case in range(240):
            events=[]
            for _ in range(rng.randrange(1,40)):
                ms=rng.choice([None,0,999,1000,1001,2999,3000,3001,4999,5000,
                               5001,6000,6001,8999,9000,10000,10001,14999,15000,
                               rng.randrange(0,16001)]) if case%5==0 else rng.randrange(0,16001)
                kind=rng.choice(['xp','xp','item','adena','consumable'])
                q=rng.choice([None,0,1,9,200])
                sp=rng.choice([None,0,3]) if kind=='xp' else None
                events.append(event(ms,kind,rng.choice(['You','YOU','Friend']),q,sp))
            rng.shuffle(events)
            data=dict(character='Hero',events=events,
                      target_tracking=dict(schema=1,saturated=False,spans=spans))
            decisions=[]
            rows=session_targets('reference',data,audit=decisions.append)['rows']
            self.assertEqual(decisions,reference(data),case)
            credited=[events[d['index']] for d in decisions]
            self.assertEqual(sum(r['reward_events'] for r in rows),len(credited),case)
            self.assertEqual(sum(r['kills'] for r in rows),sum(e[1]=='xp' for e in credited),case)
            for index,field in ((4,'xp'),(5,'sp')):
                self.assertEqual(sum(r[field] for r in rows),
                    sum(e[index] or 0 for e in credited if e[1]=='xp'),case)
            self.assertEqual(sum(r['adena'] for r in rows),
                sum(e[4] for e in credited if e[1]=='adena'),case)
            items=Counter()
            for r in rows:items.update(r['loot'])
            expected=Counter()
            for e in credited:
                if e[1]=='item':expected[e[3]]+=e[4]
            self.assertEqual(items,expected,case)

    def test_exact_two_second_window_and_duplicate_anchors(self):
        spans=[dict(start=stamp(0),end=stamp(10000),name='Bee')]
        for offset,duplicate,expected in ((2000,False,'Bee'),(2001,False,None),
                                         (2000,True,None),(0,False,None)):
            events=[event(1000),event(1000+offset,'item')]
            if duplicate:events.append(event(1000,q=None,sp=4))
            data=dict(events=events,target_tracking=dict(schema=1,saturated=False,spans=spans))
            decisions=[]
            session_targets('reference',data,audit=decisions.append)
            self.assertEqual(decisions,reference(data))
            self.assertEqual(decisions[1]['target'],expected)

    def test_stored_sequences_and_one_pass_iterables_match_reference(self):
        rng=random.Random(6357)
        spans=[dict(start=stamp(0),end=stamp(8000),name='Bee'),
               dict(start=stamp(9000),end=stamp(18000),name='Ant')]
        for case in range(80):
            events=[event(rng.choice([None,1000,2000,3000,8000,10000,12000]),
                          rng.choice(['xp','item','adena','consumable']),
                          rng.choice(['You','Friend']),rng.choice([None,0,1,50]),
                          rng.choice([None,1])) for _ in range(60)]
            data=dict(character='Hero',events=events,
                      target_tracking=dict(schema=1,saturated=False,spans=spans))
            expected=reference(data)
            reports=[]
            for seq in (events,tuple(events),iter(events)):
                decisions=[]
                reports.append(session_targets('same',dict(data,events=seq),audit=decisions.append))
                self.assertEqual(decisions,expected,case)
            self.assertEqual(reports[0],reports[1],case)
            self.assertEqual(reports[0],reports[2],case)

    def test_repeated_capture_timestamp_reuses_only_exact_parse(self):
        from unittest.mock import patch
        from target_tracking import stamp as parse
        events=[event(1000),event(1500,'item'),event(1500,'adena'),
                event(1500,'item'),event(None,'item'),event(None,'adena'),
                event(1500,'item')]
        data=dict(events=events,target_tracking=dict(schema=1,saturated=False,
                  spans=[dict(start=stamp(0),end=stamp(8000),name='Bee')]))
        decisions=[]
        with patch('target_history.stamp',wraps=parse) as parser:
            session_targets('same',data,audit=decisions.append)
        self.assertEqual(decisions,reference(data))
        parsed=[c.args[0] for c in parser.call_args_list]
        self.assertEqual(parsed.count(stamp(1000)),1)
        self.assertEqual(parsed.count(stamp(1500)),2)
        self.assertEqual(parsed.count('bad'),1)

    def test_stored_sequence_validates_late_malformed_rows_before_audit(self):
        data=dict(events=[event(1000),event(1500,'item'),('broken',)],
                  target_tracking=dict(schema=1,saturated=False,
                  spans=[dict(start=stamp(0),end=stamp(8000),name='Bee')]))
        for seq in (data['events'],tuple(data['events']),iter(data['events'])):
            decisions=[]
            with self.assertRaises(ValueError):
                session_targets('same',dict(data,events=seq),audit=decisions.append)
            self.assertEqual(decisions,[])

if __name__=='__main__':unittest.main()
