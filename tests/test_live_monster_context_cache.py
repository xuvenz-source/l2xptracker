"""Reward-model memoization must never change historical classification."""
from decimal import localcontext,ROUND_DOWN
import unittest
from unittest.mock import patch
from copy import deepcopy
import monster_library as monsters

class LiveMonsterContextTests(unittest.TestCase):
    def setUp(self):
        self.lib=monsters.empty()
        self.lib.update(active=['a','b'],default='a',full_solo=True,party_matching=True)
        self.lib['profiles']={'a':dict(level=16,xp=700,sp=35,drop={'monster':'Pincher Lv.16'}),
                              'b':dict(level=18,xp=900,sp=45,drop={'monster':'Other Lv.18'})}
        self.lib['learned']=[dict(id='a',level=19,xp=523,sp=26),
                            dict(id='a',level=19,xp=523,sp=26),
                            dict(id='b',level=20,xp=800,sp=40)]
        self.lib['party_learned']=[dict(id='a',level=19,xp=261,sp=13,party=['Friend']),
                                  dict(id='a',level=19,xp=200,sp=10,party=['Other'])]
        self.cache=monsters.LiveContextCache()

    def compare(self,previous,level=19,solo=True,party=(),reduced=False):
        expected=monsters.context(self.lib,level,solo,party,reduced_rewards=reduced)
        actual=self.cache.changed(self.lib,level,solo,party,reduced,previous)
        self.assertEqual(actual,expected if expected!=previous else None)
        return previous if actual is None else actual

    def test_input_changes_and_history_are_exact(self):
        first=self.compare(None)
        prior=deepcopy(first)
        with patch('monster_library.context',wraps=monsters.context) as calculate:
            for _ in range(20):
                self.assertIsNone(self.cache.changed(self.lib,19,True,(),False,first))
            calculate.assert_not_called()
        current=first
        edits=[lambda: self.lib['profiles']['a'].update(xp=701),
               lambda: self.lib['profiles']['a']['drop'].update(monster='Renamed'),
               lambda: self.lib['learned'][0].update(sp=25),
               lambda: self.lib['learned'].append(dict(id='b',level=19,xp=819,sp=40)),
               lambda: self.lib['active'].reverse(),
               lambda: self.lib.update(default='b'),
               lambda: self.lib.update(full_solo=False)]
        for edit in edits:
            edit();current=self.compare(current)
        self.assertEqual(first,prior)
        self.compare(None,level=None)
        self.compare(None,level=True)
        current=self.compare(None,solo=False,party=['Friend'])
        current=self.compare(current,solo=False,party=[' friend ','FRIEND'])
        self.lib['party_learned'][0]['xp']=262
        current=self.compare(current,solo=False,party=['Friend'])
        current=self.compare(current,solo=False,party=['Other'])
        current=self.compare(current,solo=False,party=['Other'],reduced=True)
        self.compare(current,level=20,solo=False,party=['Other'],reduced=True)

    def test_detached_context_on_reset_and_external_edit(self):
        first=self.compare(None)
        first['candidates'][0]['pairs'].clear()
        fixed=self.compare(first)
        self.assertNotEqual(fixed,first)
        self.assertEqual(fixed,self.compare(None))
        self.assertIsNot(fixed,self.compare(None))
        self.assertIsNone(self.cache.changed(self.lib,19,True,(),False,fixed))

    def test_decimal_context_change_and_irrelevant_library_edits(self):
        initial=self.compare(None)
        with patch('monster_library.context',wraps=monsters.context) as calculate:
            self.lib['learned'].append(dict(id='unselected',level=19,xp=1,sp=0))
            self.assertIsNone(self.cache.changed(self.lib,19,True,(),False,initial))
            calculate.assert_not_called()
            with localcontext() as ctx:
                ctx.prec=6;ctx.rounding=ROUND_DOWN
                expected=calculate(self.lib,19,True,())
                calculate.reset_mock()
                actual=self.cache.changed(self.lib,19,True,(),False,initial)
                self.assertEqual(actual,expected if expected!=initial else None)
                calculate.assert_called_once()

    def test_tracker_timeline_deduplicates_and_resets_without_rewriting_old_entries(self):
        from types import SimpleNamespace
        from tracker import App
        app=SimpleNamespace(running=True,monster_library=self.lib,party_members=[],
                            monster_contexts=[],monster_level=lambda:19)
        App.record_monster_context(app,initial=True)
        self.assertEqual(len(app.monster_contexts),1)
        self.assertEqual(app.monster_contexts[0]['at'],'')
        original=deepcopy(app.monster_contexts[0])
        for _ in range(10):App.record_monster_context(app)
        self.assertEqual(app.monster_contexts,[original])
        self.lib['profiles']['a']['xp']=701
        app.monster_level=lambda:20
        App.record_monster_context(app)
        self.assertEqual(len(app.monster_contexts),2)
        self.assertEqual(app.monster_contexts[0],original)
        self.assertTrue(app.monster_contexts[1]['at'])
        self.assertEqual(app.monster_contexts[1]['context'],monsters.context(self.lib,20,True,[]))
        app.monster_contexts=[]
        App.record_monster_context(app,initial=True)
        self.assertEqual(len(app.monster_contexts),1)
        self.assertEqual(app.monster_contexts[0]['at'],'')
        self.assertEqual(app.monster_contexts[0]['context'],monsters.context(self.lib,20,True,[]))
        app.running=False
        app.monster_level=lambda:21
        App.record_monster_context(app)
        self.assertEqual(len(app.monster_contexts),1)
