import unittest
from adena_digits_06364_replay import FIELDS,TRAINING,observations,evaluate,candidate,all_digit_observations
from adena_digits_1053 import decode
from adena_digits_1149 import masks,TRAINING as EARLIER

class Adena06364ReplayTests(unittest.TestCase):
    def test_reviewed_digit_pairs_and_reserved_fields(self):
        records=list(observations())
        self.assertEqual(len(records),3)
        self.assertEqual(len({r for _,r in records}),2)
        self.assertEqual({r[0] for _,r in records},{'8'})
        self.assertEqual(len(FIELDS)-len(TRAINING),13)
        self.assertEqual({i for i,_ in records},set(TRAINING))

    def test_no_wrong_candidate_or_regression_on_new_and_prior_fields(self):
        for source,expected,before,after in evaluate():
            with self.subTest(source=source):
                self.assertIn(after[0],(None,expected))
                if before[0]==expected:self.assertEqual(after[0],expected)
                print('06364 numeric replay',source,expected,before,after)
        for r in EARLIER:
            before=decode(*masks(r));after=candidate(*masks(r))
            self.assertIn(after[0],(None,r[1]))
            if before[0]==r[1]:self.assertEqual(after[0],r[1])

    def test_full_training_expansion_retains_reserved_cohort_and_prior_controls(self):
        from test_adena_digits_1149 import CONTROLS
        records=list(all_digit_observations())
        self.assertEqual(len(records),9)
        self.assertEqual({i for i,_ in records},set(TRAINING))
        self.assertEqual({r[0] for _,r in records},set('01238'))
        for r in (*FIELDS,*EARLIER,*CONTROLS):
            with self.subTest(source=r[0],amount=r[1]):
                low,high=masks(r)
                before=candidate(low,high)
                after=candidate(low,high,all_digits=True)
                self.assertIn(after[0],(None,r[1]))
                if before[0]==r[1]:self.assertEqual(after[0],r[1])
                print('06364 all-digit replay',r[0],r[1],before,after)

    def test_experimental_candidate_rejects_invalid_geometry(self):
        import numpy as np
        for lo,hi in ((None,None),(np.zeros((8,5),bool),np.zeros((8,5),bool)),
                      (np.zeros((9,5),bool),np.ones((9,5),bool))):
            for mode in (False,True):
                self.assertIsNone(candidate(lo,hi,all_digits=mode)[0])

if __name__=='__main__':unittest.main()
