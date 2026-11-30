import tempfile
import unittest
from pathlib import Path
from monster_library import empty,profile,context,learn,classify,save,load,learning_signature


class SignatureLearningTests(unittest.TestCase):
    def setUp(self):
        self.p=profile(dict(monster='Wolf',rows=[],selected=[]),16,100,5)
        self.lib=empty()
        self.lib['profiles'][self.p['id']]=self.p
        self.lib['active']=[self.p['id']]
        self.event=('t','xp','You','XP / SP',87,4,'fixture')

    def records(self,ctx):
        return {'0':dict(context=ctx,xp=87,sp=4)}

    def test_learn_solo_with_matching_disabled_and_reuse_after_enable(self):
        ctx=context(self.lib,20,True)
        self.assertFalse(ctx['normal'])
        self.assertTrue(ctx['solo'])
        item=learn(self.lib,self.records(ctx),[0],self.p)
        learn(self.lib,self.records(ctx),[0],self.p)
        self.assertEqual(self.lib['learned'],[item])
        self.assertIsNone(classify(self.event,context(self.lib,20,True))['id'])
        self.lib['full_solo']=True
        self.assertEqual(classify(self.event,context(self.lib,20,True))['method'],'signature')
        self.assertIsNone(classify(self.event,context(self.lib,21,True))['id'])
        self.assertIsNone(classify(self.event,context(self.lib,20,False))['id'])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'preferences.json'
            save(self.lib,path)
            restored=load(path)
            self.assertEqual(restored['learned'],[item])
            self.assertEqual(classify(self.event,context(restored,20,True))['method'],'signature')

    def test_reject_party_unknown_level_and_legacy_unconfirmed_context(self):
        for ctx in (context(self.lib,20,False),context(self.lib,None,True),dict(level=20,normal=False)):
            with self.subTest(ctx=ctx):
                with self.assertRaises(ValueError):learn(self.lib,self.records(ctx),[0],self.p)
        self.assertEqual(self.lib['learned'],[])

    def test_legacy_confirmed_solo_still_learns(self):
        self.assertEqual(learning_signature(self.records(dict(level=20,normal=True)),[0]),(20,87,4))

    def test_mixed_rewards_and_partial_reviews_rejected(self):
        records=self.records(context(self.lib,20,True))
        records['1']=dict(records['0'],xp=88)
        with self.assertRaises(ValueError):learn(self.lib,records,[0,1],self.p)
        records['1']['xp']=None
        with self.assertRaises(ValueError):learn(self.lib,records,[1],self.p)
        self.assertEqual(self.lib['learned'],[])

    def test_party_learning_is_separate_and_roster_scoped(self):
        ctx=context(self.lib,20,False,['Alice','Bob'])
        item=learn(self.lib,self.records(ctx),[0],self.p,party=True)
        self.assertEqual(item['party'],['alice','bob'])
        self.assertEqual(self.lib['learned'],[])
        self.assertIsNone(classify(self.event,context(self.lib,20,False,['Bob','Alice']))['id'])
        self.lib['party_matching']=True
        self.assertEqual(classify(self.event,context(self.lib,20,False,['BOB','alice']))['method'],'party_signature')
        for level,solo,roster in [(20,False,['Alice']), (21,False,['Alice','Bob']), (20,True,[]), (20,False,['Alice','Carol'])]:
            self.assertIsNone(classify(self.event,context(self.lib,level,solo,roster))['id'])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'preferences.json'
            save(self.lib,path)
            restored=load(path)
            self.assertEqual(restored['party_learned'],[item])
            self.assertTrue(restored['party_matching'])
            self.assertEqual(classify(self.event,context(restored,20,False,['Alice','Bob']))['method'],'party_signature')

    def test_party_ambiguous_and_incomplete_roster_signatures_abstain(self):
        other=profile(dict(monster='Bear',rows=[],selected=[]),18,120,7)
        self.lib['profiles'][other['id']]=other
        self.lib['active'].append(other['id'])
        self.lib['party_matching']=True
        ctx=context(self.lib,20,False,['Alice'])
        learn(self.lib,self.records(ctx),[0],self.p,party=True)
        self.assertIsNone(classify(self.event,context(self.lib,20,False,['Alice']))['id'])
        learn(self.lib,self.records(ctx),[0],other,party=True)
        self.assertEqual(classify(self.event,context(self.lib,20,False,['Alice']))['method'],'ambiguous')

    def test_party_mixed_rosters_or_missing_capture_context_rejected(self):
        records=self.records(context(self.lib,20,False,['Alice']))
        records['1']=dict(records['0'],context=context(self.lib,20,False,['Bob']))
        with self.assertRaises(ValueError):learn(self.lib,records,[0,1],self.p,party=True)
        with self.assertRaises(ValueError):learn(self.lib,records,[0],self.p)
        with self.assertRaises(ValueError):learn(self.lib,self.records(context(self.lib,20,False)),[0],self.p,party=True)
        self.assertEqual(self.lib['party_learned'],[])

    def test_confirmed_learning_activates_and_survives_restart(self):
        from monster_library import activate_learned_signature
        self.lib['active']=[]
        self.event=('t','xp','You','XP / SP',87,4,'fixture')
        item=learn(self.lib,self.records(context(self.lib,20,True)),[0],self.p)
        activate_learned_signature(self.lib,item)
        activate_learned_signature(self.lib,item)
        self.assertEqual(self.lib['active'],[self.p['id']])
        self.assertTrue(self.lib['full_solo'])
        self.assertFalse(self.lib['party_matching'])
        self.assertIsNone(self.lib['default'])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'preferences.json'
            save(self.lib,path)
            restored=load(path)
            self.assertEqual(restored['learned'],[item])
            self.assertEqual(classify(self.event,context(restored,20,True))['id'],self.p['id'])
            self.assertIsNone(classify(self.event,context(restored,21,True))['id'])
            self.assertIsNone(classify(self.event,context(restored,20,False,['Alice']))['id'])
            restored['full_solo']=False
            self.assertIsNone(classify(self.event,context(restored,20,True))['id'])

    def test_confirmed_party_activation_preserves_solo_and_default(self):
        from monster_library import activate_learned_signature
        self.lib['default']=self.p['id']
        item=learn(self.lib,self.records(context(self.lib,20,False,['Alice'])),[0],self.p,party=True)
        activate_learned_signature(self.lib,item)
        self.assertFalse(self.lib['full_solo'])
        self.assertTrue(self.lib['party_matching'])
        self.assertEqual(self.lib['default'],self.p['id'])
        self.lib['default']=None
        self.assertEqual(classify(self.event,context(self.lib,20,False,['ALICE']))['method'],'party_signature')
        self.assertIsNone(classify(self.event,context(self.lib,20,False,['Bob']))['id'])

    def test_activation_does_not_resolve_ambiguous_signatures(self):
        from monster_library import activate_learned_signature
        other=profile(dict(monster='Bear',rows=[],selected=[]),18,120,7)
        self.lib['profiles'][other['id']]=other
        for p in (self.p,other):
            item=learn(self.lib,self.records(context(self.lib,20,True)),[0],p)
            activate_learned_signature(self.lib,item)
        self.assertEqual(classify(self.event,context(self.lib,20,True))['method'],'ambiguous')

