"""Visual changes never create, deduplicate or authorize reward events."""
import copy,unittest
from target_reward_correlation import correlate
from target_bar_witness_replay import transitions


def t(n):return f'2026-12-10T10:00:{n:06.3f}'
def row(i,n,seconds,name='Bee'):
    return dict(id=i,columns=n,captured=t(seconds),name=name,geometry='a')
def reward(seconds,xp=100,sp=5,actor='You',kind='xp'):
    return (t(seconds) if seconds is not None else 'invalid',kind,actor,'XP / SP',xp,sp,'')
def change(i=1,start=1,end=2):return transitions([row(i,9,start),row(i+1,0,end)])['changes'][0]


class CorrelationTests(unittest.TestCase):
    def test_subset_default_and_complete_are_distinct(self):
        changes=[change()];events=[reward(2.824,xp=1622,sp=None),reward(2.1,actor='Other')]
        before=copy.deepcopy((changes,events))
        r=correlate(changes,events)
        self.assertEqual(r['counts'],{'unique_in_retained_subset':1})
        self.assertEqual(r['details'][0]['offset_us'],824000)
        self.assertEqual(r['details'][0]['reward_fields'],'partial')
        self.assertEqual(r['details'][0]['reward_index'],0)
        self.assertEqual(correlate(changes,events,complete_ledger=True)['counts'],{'unique_observed_reward':1})
        self.assertEqual((changes,events),before)

    def test_boundary_duplicate_and_untimed_competitors(self):
        c=[change()]
        self.assertEqual(correlate(c,[reward(1),reward(4.001)])['counts'],{'no_observed_reward':1})
        self.assertEqual(correlate(c,[reward(4)])['details'][0]['offset_us'],2000000)
        self.assertEqual(correlate(c,[reward(1.5)])['details'][0]['offset_us'],-500000)
        self.assertEqual(correlate(c,[reward(2),reward(2)])['counts'],{'competing_rewards':1})
        self.assertEqual(correlate(c,[reward(2),reward(None)])['counts'],{'untimed_competitor':1})

    def test_overlapping_visual_windows_do_not_share_reward(self):
        c=[change(1,1,2),change(4,2.5,3.5)]
        r=correlate(c,[reward(3)])
        self.assertEqual(r['counts'],{'competing_transitions':2})
        self.assertTrue(all(d['reward_index'] is None for d in r['details']))
        r=correlate(c,[reward(1.5),reward(5)])
        self.assertEqual(r['counts'],{'unique_in_retained_subset':2})
        self.assertEqual([d['reward_index'] for d in r['details']],[0,1])

    def test_original_indices_and_invalid_rewards(self):
        c=[change()]
        r=correlate(c,[reward(2.1,kind='adena'),reward(3),reward(1,actor='Party')])
        self.assertEqual(r['details'][0]['reward_index'],1)
        self.assertEqual(correlate(c,[reward(3,xp=True)])['counts'],{'invalid_reward':1})
        self.assertEqual(correlate(c,[reward(3,xp=None,sp=None)])['counts'],{'no_observed_reward':1})

    def test_invalid_transition_and_scope_fail_closed(self):
        for patch in (dict(id=4),dict(before=0),dict(after=False),dict(captured=t(5)),dict(name='unknown')):
            with self.assertRaises(ValueError):correlate([dict(change(),**patch)],[])
        with self.assertRaises(ValueError):correlate([change(),change()],[])
        with self.assertRaises(ValueError):correlate([],[],complete_ledger=1)
        self.assertEqual(correlate([],[])['counts'],{})

if __name__=='__main__':unittest.main()
