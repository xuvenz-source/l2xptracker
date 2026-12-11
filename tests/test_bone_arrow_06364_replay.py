import unittest
import numpy as np
from bone_arrow_06364_replay import cases,inspect,SAMPLES

class BoneArrow06364Tests(unittest.TestCase):
    def test_three_reserved_stack_fields_and_full_comparison(self):
        rows=list(cases())
        self.assertEqual([(i,n) for i,n,_ in rows],list(SAMPLES))
        for i,n,row in rows:
            with self.subTest(source=i):
                result=inspect(row)
                self.assertEqual(result['reason'],'inspected')
                self.assertEqual(len(result['tokens']),6)
                self.assertEqual(len(result['name_words']),2)
                for mode,(value,reason) in result['quantities'].items():
                    self.assertIn(value,(None,n),mode)
                baseline=result['quantities']['baseline'][0]
                if baseline==n:self.assertEqual(result['quantities']['all_digits'][0],n)
                full,why=result['full']
                if full is not None:self.assertEqual(full[1],('explicit',('You','Bone Arrow',n)))
                print('06364 Bone Arrow replay',i,n,result)

    def test_unknown_or_clipped_rows_do_not_reach_fields(self):
        self.assertNotEqual(inspect(np.zeros((18,345,3),np.uint8))['reason'],'inspected')
        _,_,row=next(cases());row[0,20:30]=(255,255,0)
        self.assertEqual(inspect(row)['reason'],'edge_pixels')

if __name__=='__main__':unittest.main()
