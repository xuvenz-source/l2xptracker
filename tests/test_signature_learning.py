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
