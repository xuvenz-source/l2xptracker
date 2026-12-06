import unittest
from collections import Counter
from bundle_06346_0913_replay import cases,run_replay
from evidence_release_gate import verify_loot_report


class Bundle063460913Tests(unittest.TestCase):
    def test_distinct_recorded_pairs_and_reference_labels(self):
        loot=list(cases('loot_suffix'));reward=list(cases('reward'))
        self.assertEqual([(n,label) for n,_,label,_,_ in loot],[
            (1,(35,'Wooden Arrow.')),(2,(2,'Varnish.')),(3,(98,'Wooden Arrow.')),
            (5,(118,'Wooden Arrow.')),(6,(3,'Silver Nugget.')),(10,(26,'Wooden Arrow.')),
            (11,(86,'Wooden Arrow.')),(12,(4,'Iron Ore.'))])
        self.assertEqual(Counter(p for _,p,_,_,_ in reward),{'xp':4,'adena':2})
        self.assertEqual([(n,label) for n,p,label,_,_ in reward if p=='adena'],[(9,(128,)),(17,(122,))])
        self.assertEqual(len({(p,a.shape,a.tobytes(),b.tobytes()) for _,p,_,a,b in loot+reward}),14)

    def test_no_wrong_numeric_or_suffix_candidates_and_negative_controls(self):
        report=run_replay()
        for row in report['rewards']:
            for mode in ('strict','expanded'):
                r=row[mode]
                self.assertIn(r['candidate'],(None,row['expected']))
                for t in r['tokens']:
                    self.assertIn(t['candidate'],(None,t['expected']))
        verify_loot_report(report['loot'],8)
        self.assertEqual(run_replay(),report)
