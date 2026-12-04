"""Long-session monster matching: retain exact context and capture-time semantics."""
import unittest
from unittest.mock import patch
from bisect import bisect_right
from monster_library import context,at_context,sync,empty,expected,party_key,classify,LiveMonsterCounts

def previous_context(lib,level,solo,party_members=(),reduced_rewards=False):
    # Formula is a candidate model, not a proven rule for every server state.
    reduced=reduced_rewards is True
    enabled=bool(lib['full_solo'] and solo and type(level) is int and not reduced)
    party=party_key(party_members) if not solo else ()
    party_enabled=bool(lib.get('party_matching') and party and type(level) is int and not reduced)
    candidates=[]
    for k in lib['active']:
        p=lib['profiles'][k];pair=expected(p,level) if enabled else None
        pairs=[list(pair)] if pair is not None else []
        if enabled:
            pairs.extend([x['xp'],x['sp']] for x in lib['learned'] if x['id']==k and x['level']==level)
        if party_enabled:
            pairs.extend([x['xp'],x['sp']] for x in lib.get('party_learned',[]) if x['id']==k and x['level']==level and party_key(x['party'])==party)
        candidates.append(dict(id=k,name=p['drop']['monster'],pairs=pairs))
    default=next((dict(id=p['id'],name=p['name']) for p in candidates if p['id']==lib.get('default')),None)
    result=dict(level=level,normal=enabled,solo=bool(solo),party=list(party),party_matching=party_enabled,candidates=candidates,default=default)
    if reduced:result['reduced_rewards']=True
    return result


class CountedList(list):
    def __init__(self,values):
        super().__init__(values)
        self.iterations=0
    def __iter__(self):
        self.iterations+=1
        return super().__iter__()

class MonsterContextEfficiencyTests(unittest.TestCase):
    def library(self,n=8):
        lib=empty()
        for i in range(n):
            key=str(i)
            lib['profiles'][key]=dict(id=key,level=20+i%5,xp=300+i,sp=10+i,drop={'monster':f'Monster {i} Lv.{20+i%5}'})
            lib['active'].append(key)
            lib['learned'].extend([dict(id=key,level=22,xp=100+i,sp=5),dict(id=key,level=21,xp=100+i,sp=3),dict(id=key,level=22,xp=100+i,sp=5)])
            lib['party_learned'].extend([dict(id=key,level=22,xp=150+i,sp=4,party=['Bob','Alice']),dict(id=key,level=22,xp=50+i,sp=2,party=['Other']),dict(id=key,level=23,xp=90+i,sp=3,party=['alice','bob'])])
        lib['default']='0' if n else None
        lib['full_solo']=True;lib['party_matching']=True
        return lib

    def test_context_matches_previous_for_solo_party_reduced_unknown_and_inactive(self):
        lib=self.library()
        lib['active'].remove('3')
        lib['profiles']['2']['xp']=None
        for level in (None,20,21,22,23,30):
            for solo,party in ((True,()),(False,['BOB','Alice','you','Alice']), (False,['Other']), (False,[])):
                for reduced in (True,False):
                    with self.subTest(level=level,solo=solo,party=party,reduced=reduced):
                        self.assertEqual(context(lib,level,solo,party,reduced),previous_context(lib,level,solo,party,reduced))
        for solo in (True,False):
            self.assertEqual(context(self.library(0),22,solo,['Alice']),previous_context(self.library(0),22,solo,['Alice']))

    def test_learned_library_scanned_once_and_only_for_active_mode(self):
        lib=self.library(100)
        lib['learned']=CountedList(lib['learned'])
        lib['party_learned']=CountedList(lib['party_learned'])
        context(lib,22,True)
        self.assertEqual(lib['learned'].iterations,1)
        self.assertEqual(lib['party_learned'].iterations,0)
        context(lib,22,False,['Alice','Bob'])
        self.assertEqual(lib['learned'].iterations,1)
        self.assertEqual(lib['party_learned'].iterations,1)
        context(lib,22,True,reduced_rewards=True)
        context(lib,None,False,['Alice','Bob'])
        self.assertEqual(lib['learned'].iterations,1)
        self.assertEqual(lib['party_learned'].iterations,1)

    def test_context_search_preserves_exact_boundary_and_last_equal_timestamp(self):
        class Timeline(list):
            def __iter__(self):
                raise AssertionError('timeline must not be copied or scanned')
        rows=[dict(at=f'{i:05}',context={'id':i}) for i in range(4096)]
        rows.insert(2001,dict(at='02000',context={'id':'later'}))
        timeline=Timeline(rows)
        for ts in ('','00000','00001','02000','02000.5','04095','99999'):
            i=bisect_right([c['at'] for c in rows],ts)-1
            expected=rows[i]['context'] if i>=0 else dict(level=None,normal=False,candidates=[])
            self.assertIs(at_context(timeline,ts),expected) if i>=0 else self.assertEqual(at_context(timeline,ts),expected)

    def test_sync_and_live_counts_preserve_capture_context_and_manual_assignments(self):
        lib=self.library(2)
        first=context(lib,22,True)
        second=context(lib,22,False,['Alice','Bob'])
        timeline=[dict(at='001',context=first),dict(at='003',context=second)]
        events=[('002','xp','You','XP / SP',100,5,''),
                ('004','xp','You','XP / SP',150,4,''),
                ('005','item','You','Stem',1,0,'')]
        records={}
        cache=LiveMonsterCounts()
        self.assertEqual(cache.update(events,records,timeline,True)[0],{'0':2})
        self.assertIs(records['0']['context'],first)
        self.assertIs(records['1']['context'],second)
        self.assertEqual(records['0']['method'],'signature')
        self.assertEqual(records['1']['method'],'party_signature')
        original=records['0']
        records['0']=dict(original,method='manual_unknown',id=None,name=None)
        events[0]=('002','xp','You','XP / SP',101,5,'')
        events.append(('002','xp','You','XP / SP',101,5,''))
        cache.invalidate()
        result,names,unknown=cache.update(events,records,timeline,True)
        self.assertEqual(records['0']['method'],'manual_unknown')
        self.assertIs(records['3']['context'],first)
        self.assertEqual(result,{'0':1,'1':1})
        self.assertEqual(unknown,1)
