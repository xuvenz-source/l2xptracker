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

    def test_native_threshold_benchmark_covers_profiles_and_exact_parity(self):
        from benchmark_recognition import native_threshold_benchmark
        result=native_threshold_benchmark(1,row_count=4,repeats=2)['results']
        self.assertEqual(len(result),6)
        self.assertEqual({r['profile'] for r in result},{'xp','adena','shot'})
        self.assertTrue(all(r['identical'] and r['rows']==4 for r in result))
        self.assertTrue(all(r['baseline_batch_ms']>=0 and r['optimized_batch_ms']>=0 for r in result))
