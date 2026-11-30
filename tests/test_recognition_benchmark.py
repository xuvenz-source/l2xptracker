import unittest
from benchmark_recognition import replay, UNLABELLED


class RecognitionBenchmarkTests(unittest.TestCase):
    def test_separates_disagreement_from_unlabelled_accuracy(self):
        rows=[(('agree',),1),(('conflict',),2),(('new',),UNLABELLED),
              (('baseline',),4),(('empty',),None)]
        a={'agree':1,'conflict':2,'new':None,'baseline':4,'empty':None}
        b={'agree':1,'conflict':3,'new':9,'baseline':None,'empty':None}
        result=replay(rows,a.get,b.get,1)
        self.assertEqual(result['comparisons'],dict(agree=1,conflict=1,
                         candidate_only=1,baseline_only=1,both_abstain=1))
        self.assertEqual(result['outcomes']['candidate']['wrong'],1)
        self.assertEqual(result['outcomes']['candidate']['unlabelled_candidate'],1)
        self.assertEqual(result['outcomes']['combined']['correct'],3)
        self.assertEqual(result['outcomes']['combined']['new_candidate'],1)
