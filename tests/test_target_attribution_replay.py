import unittest
from target_attribution_replay import replay_attribution


def t(s):return f'2026-12-08T07:00:{s:06.3f}'
def observe(s,name,key=1):return dict(key=key,captured=t(s),name=name)
def xp(s):return (t(s),'xp','You','XP / SP',700,35,'')
def item(s):return (t(s),'item','You','Thread',1,None,'')


class AttributionReplayTests(unittest.TestCase):
    def test_switches_interrupts_and_temporal_competition(self):
        trace=dict(observations=[observe(1,'Bee'),observe(2,'Bee'),observe(3,'Bee'),
             observe(4,'Bee'),{'interrupt':True},observe(5,'Ant'),observe(6,'Ant'),
             observe(7,'Ant'),observe(8,'Ant'),observe(9,'Ant')],
             events=[xp(2.5),item(3),xp(4.5),xp(6.5),item(7),xp(7.5),item(8.5)],
             labels={'0':'Bee','1':'Bee','2':None,'3':'Ant','4':None,'5':'Ant','6':None})
        result=replay_attribution(trace)
        self.assertEqual(result['counts'],dict(correct_association=3,
            correct_abstention=3,missed_association=1))
        self.assertEqual(len(result['tracking']['spans']),2)
        self.assertEqual(result['details'][1]['reason'],'competing_xp')

    def test_wrong_and_false_associations_are_separate(self):
        trace=dict(observations=[observe(1,'Bee'),observe(2,'Bee'),observe(3,'Bee'),observe(4,'Bee')],
                   events=[xp(2.5),xp(3),xp(3.5),xp(8)],
                   labels={'0':'Ant','1':None,'2':'bee','3':'Bee'})
        result=replay_attribution(trace)
        self.assertEqual(result['counts'],dict(wrong_target=1,false_association=1,
            correct_association=1,missed_association=1))
        trace['labels']['9']='Bee'
        with self.assertRaises(ValueError):replay_attribution(trace)
