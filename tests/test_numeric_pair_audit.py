import unittest
import numpy as np
from numeric_pair_audit import audit,compare
from adena_digits_06364_replay import FIELDS
from adena_digits_1149 import masks

class NumericPairAuditTests(unittest.TestCase):
    def test_distinguishes_missing_pair_and_conflicting_shapes(self):
        low=np.ones((9,2),bool);high=low.copy()
        bits=np.packbits(low).tobytes()
        a={2:{bits:{'8'}}};b={2:{bits:{'8'}}}
        result=audit(low,high,(a,b,{}))
        self.assertEqual(result['relation'],'agree')
        self.assertEqual(result['runs'][0]['state'],'missing_pair')
        result=audit(low,high,(a,b,{2:{(bits,bits):{'8'}}}))
        self.assertEqual(result['runs'][0]['state'],'witnessed')
        result=audit(low,high,(a,{2:{bits:{'6'}}},{}))
        self.assertEqual(result['relation'],'conflict')
        self.assertEqual(result['runs'][0]['state'],'conflicting_shape')
        self.assertEqual(audit(low,high,(a,{},{}))['runs'][0]['state'],'missing_shape')
        self.assertEqual(audit(low,high,({2:{bits:{'8','6'}}},b,{}))['runs'][0]['state'],'ambiguous_shape')

    def test_invalid_masks_never_invoke_indexes(self):
        self.assertEqual(audit(None,None,None)['reason'],'geometry')
        low=np.zeros((9,2),bool)
        self.assertEqual(audit(low,low,None)['reason'],'boundary')
        self.assertEqual(audit(low,~low,None)['reason'],'geometry')

    def test_reviewed_fields_report_all_modes_without_training(self):
        for r in FIELDS:
            result=compare(*masks(r))
            self.assertEqual(set(result),{'baseline','eight_overlay','all_digits'})
            for report in result.values():
                self.assertEqual(report['reason'],'compared')
                self.assertTrue(report['runs'])
            print('06364 digit failure audit',r[0],result)

if __name__=='__main__':unittest.main()
