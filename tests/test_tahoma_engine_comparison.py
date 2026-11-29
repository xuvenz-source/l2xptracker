import unittest
import numpy as np
from compare_tahoma_engines import score, ranking


class EngineComparisonTests(unittest.TestCase):
    def test_digit_only_reference_and_cross_label_conflict(self):
        a=np.array([[1,0],[1,1]],bool)
        b=np.array([[1,1],[0,1]],bool)
        ref={'1':(a,), '2':(b,), '%':(a,)}
        clean=score({'1':a,'2':b},ref)
        conflict=score({'1':a,'2':a},ref)
        self.assertEqual(clean['known'],2)
        self.assertEqual(clean['exact'],2)
        self.assertEqual(clean['reference_conflict_digits'],'')
        self.assertEqual(conflict['reference_conflict_digits'],'2')
        self.assertEqual(conflict['unique_exact'],0)
        self.assertGreater(ranking(clean),ranking(conflict))

    def test_missing_digits_cannot_rank_as_complete(self):
        ref={}
        complete={str(i):np.ones((i+1,1),bool) for i in range(10)}
        missing=score({},ref)
        full=score(complete,ref)
        self.assertEqual(missing['missing_digits'],'0123456789')
        self.assertEqual(full['generated_digits'],10)
        self.assertGreater(ranking(full),ranking(missing))
