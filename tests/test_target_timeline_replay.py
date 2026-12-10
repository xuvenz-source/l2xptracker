import unittest
from target_timeline_replay import compare_timeline

def frame(i,t,*,width=160):
    return (dict(id=i,captured=f'2026-12-10T00:00:{t:06.3f}',width=width,height=45,
                 name=dict(left=19,top=4,width=125,height=18)),None)

def detail(i,name,state='target',bar='anchored_red_witness',expected=None):
    return dict(id=i,state=state,expected=(expected or name) if state=='target' else None,
                actual=name,raw_bar_status=bar)

class TimelineReplayTests(unittest.TestCase):
    def test_empty_bar_retains_name_and_absence_ends_at_last_observation(self):
        samples=[frame(i,i*2) for i in range(1,6)]
        details=[detail(1,'Bee'),detail(2,'Bee'),detail(3,'Bee',bar='no_red_witness'),
                 detail(4,'Bee',bar='no_red_witness'),detail(5,None,'no_target','no_red_witness')]
        result=compare_timeline(samples,details)
        self.assertEqual(result['counts']['correct_confirmation'],3)
        self.assertEqual(result['counts']['named_red_to_named_no_red'],1)
        self.assertEqual(result['counts']['named_no_red_to_no_name_read'],1)
        self.assertEqual(result['candidate_spans'],result['reference_spans'])
        self.assertEqual(result['candidate_spans'][0]['end'],'2026-12-10T00:00:08.000000')

    def test_gaps_unlabelled_and_geometry_changes_break_confirmation(self):
        samples=[frame(1,1),frame(2,2),frame(4,3),frame(5,4),
                 frame(6,5,width=161),frame(7,6,width=161),frame(8,7,width=161),
                 frame(9,8,width=161),frame(10,12,width=161)]
        rows=[detail(i,'Bee') for i in (1,2,4,5,6,8,9,10)]
        result=compare_timeline(samples,rows)
        self.assertEqual(result['counts']['discontinuities'],3)
        self.assertEqual(result['counts']['unlabelled'],1)
        self.assertEqual(result['counts']['correct_confirmation'],3)
        self.assertEqual(len(result['candidate_spans']),3)

    def test_wrong_identity_scored_without_label_repair(self):
        result=compare_timeline([frame(1,1),frame(2,2)],
                                [detail(i,'Ant',expected='Bee') for i in (1,2)])
        self.assertEqual(result['counts']['false_confirmation'],1)
        self.assertEqual(result['candidate_spans'][0]['name'],'Ant')
        self.assertEqual(result['reference_spans'][0]['name'],'Bee')

if __name__=='__main__':unittest.main()
