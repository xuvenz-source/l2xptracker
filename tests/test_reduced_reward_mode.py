"""Manual reduced-reward periods cannot poison normal signatures."""
import unittest
from unittest.mock import Mock,patch
from monster_library import empty,profile,context,classify,learning_signature,sync,suggestions
from tracker import App,parse
from history import totals_for,count_kills

def event(ts,xp,sp):
    text=f'You have acquired {xp} XP and {sp} SP.'
    return (ts,*parse(text),text)

class ReducedRewardTests(unittest.TestCase):
    def setUp(self):
        self.lib=empty()
        p=profile(dict(monster='Wolf',rows=[],selected=[]),20,100,5)
        other=profile(dict(monster='Fox',rows=[],selected=[]),20,50,5)
        for item in (p,other):
            self.lib['profiles'][item['id']]=item
            self.lib['active'].append(item['id'])
        self.lib['full_solo']=True
        self.lib['party_matching']=True
        self.lib['party_learned']=[dict(id=p['id'],level=20,xp=50,sp=5,party=['guest'])]
        self.p=p
        self.half=event('b',50,5)

    def test_reduced_mode_blocks_false_exact_match_and_learning(self):
        normal=context(self.lib,20,True)
        self.assertEqual(classify(self.half,normal)['name'],'Fox Lv.20')
        reduced=context(self.lib,20,True,reduced_rewards=True)
        self.assertFalse(reduced['normal'])
        self.assertIsNone(classify(self.half,reduced)['id'])
        self.assertEqual(suggestions(self.half,reduced),[])
        with self.assertRaisesRegex(ValueError,'reduced-reward'):
            learning_signature({'0':dict(context=reduced,xp=50,sp=5)},[0])

    def test_reduced_party_mode_blocks_signature_and_learning(self):
        reduced=context(self.lib,20,False,['Guest'],True)
        self.assertFalse(reduced['party_matching'])
        self.assertIsNone(classify(self.half,reduced)['id'])
        with self.assertRaisesRegex(ValueError,'reduced-reward'):
            learning_signature({'0':dict(context=reduced,xp=50,sp=5)},[0],party=True)

    def test_default_assignment_remains_explicit_and_raw_rewards_unchanged(self):
        self.lib['default']=self.p['id']
        result=classify(self.half,context(self.lib,20,True,reduced_rewards=True))
        self.assertEqual(result['method'],'default')
        self.assertEqual(result['xp'],50)
        self.assertEqual(totals_for([self.half])['You','XP / SP'],50)
        self.assertEqual(count_kills([self.half]),1)

    def test_delayed_ocr_respects_capture_time_not_current_mode(self):
        timeline=[dict(at='',context=context(self.lib,20,True)),
                  dict(at='b',context=context(self.lib,20,True,reduced_rewards=True)),
                  dict(at='d',context=context(self.lib,20,True))]
        rows=[event('e',100,5),event('c',50,5),event('a',100,5)]
        records={}
        sync(rows,records,timeline)
        self.assertEqual([records[str(i)]['id'] for i in range(3)],[self.p['id'],None,self.p['id']])
        self.assertTrue(records['1']['context']['reduced_rewards'])

    def test_session_control_does_not_modify_saved_history_or_preferences(self):
        app=App.__new__(App);app.running=False;app.pending=0
        app.monster_contexts=[dict(at='',context={'normal':True})]
        app.record_monster_context=Mock();app.save_session=Mock()
        self.assertTrue(app.set_reduced_reward_mode(True))
        self.assertTrue(app.reduced_reward_mode())
        self.assertEqual(app.monster_contexts,[dict(at='',context={'normal':True})])
        app.save_session.assert_not_called()
        app.running=True;app.pending=2;app.session_reduced_rewards=False
        self.assertFalse(app.reduced_reward_mode())
        self.assertTrue(app.set_reduced_reward_mode(True))
        self.assertTrue(app.reduced_reward_mode())
        app.record_monster_context.assert_called_once()
        app.save_session.assert_called_once_with(quiet=True)
        app.running=False
        self.assertFalse(app.set_reduced_reward_mode(False))
        self.assertTrue(app.reduced_reward_mode())
