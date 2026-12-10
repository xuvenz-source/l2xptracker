"""Direct field pixel replay from 11:49 archive; no expected text in reader."""
import unittest
from unittest.mock import patch
import numpy as np
from glyph_core import unpack_mask
from sp_grade_1149 import SP_RECORDS,GRADE_RECORDS,indexes,decode

SP=(
    (2,82,11,"71d10620a017051022040063e0","71d106208013051022040063e0"),
    (4,82,11,"71d10620a017051022044073e0","71d10620a013051022040063e0"),
    (14,82,11,"71d10620a017051022040063e0","71d106208013051022040063e0"),
    (15,82,11,"71d10620a017051022040073e0","71d10620a013051022040063e0"),
    (16,37,12,"e3f101002602004104108000c100","e3f101002402004100108000c100"),
)
GRADE=(
    (9,"D-Grade.",48,"f000e00004008402000004008004029c3c3082040202040882047202448882e4121244f8800412224480840212224401f001e21a3439","f000e00004008402000004008000029c1c3082040202040882047202448082e4121244f8800412224480840212224401f001e21a3431"),
    (10,"D-Grade.",48,"f001e00004008402000004008004029c3c3082040202040882047202448882e4121244f8800412224480840212224401f001e21a3439","f000e00004008402000004008004029c1c3082040202040882047202448082e4121244f8800412224480840212224401f000c21a3431"),
    (13,"D-Grade.",48,"f000e00004008402000004008004029c3c3082040202040882047202448082e4121244f8800412224480840212224401f001e21a3439","f000e00004008402000004008000029c1c3082040202040882047202448082e4121244f8800412224480840212224401f000c21a3431"),
)

def pair(row):
    _,_,w,l,r=row
    return tuple(unpack_mask(bytes.fromhex(x),9,w) for x in (l,r))


class SPGrade1149Tests(unittest.TestCase):
    def test_training_intervals_match_actual_field(self):
        for row,records,bounds in ((SP[0],SP_RECORDS[:2],((0,5),(6,11))),
            (SP[1],(SP_RECORDS[2],SP_RECORDS[1]),((0,5),(6,11))),
            (GRADE[0],GRADE_RECORDS,((0,7),(8,11),(13,20),(22,25),(26,31),(33,38),(40,45),(47,48)))):
            masks=pair(row)
            covered=np.zeros(row[2],bool)
            for (x,y),(label,h,w,l,r) in zip(bounds,records):
                covered[x:y]=True
                self.assertEqual(w,y-x)
                for m,bits in zip(masks,(l,r)):
                    self.assertEqual(np.packbits(m[:,x:y]).tobytes().hex(),bits)
            for m in masks:self.assertFalse(m[:,~covered].any())
        # Native D is already intact in both conflicting grade captures.
        for row in GRADE:
            for m in pair(row):
                self.assertEqual(np.packbits(m[:,:7]).tobytes().hex(),GRADE_RECORDS[0][3])

    def test_compare_actual_fields_and_preserve_correct_baseline(self):
        for field,rows in (('sp',SP),('grade',GRADE)):
            for row in rows:
                old=decode(*pair(row),field)
                new=decode(*pair(row),field,expanded=True)
                self.assertIn(old[0],(None,row[1]))
                self.assertIn(new[0],(None,row[1]))
                if old[0] is not None:self.assertEqual(new[0],old[0])
                print('1149 field replay',field,row[0],old,new)
        self.assertEqual(pair(SP[0])[0].tobytes(),pair(SP[2])[0].tobytes())
        self.assertEqual(pair(SP[0])[1].tobytes(),pair(SP[2])[1].tobytes())

    def test_no_expected_grade_repair_or_field_cross_reuse(self):
        low,high=pair(GRADE[0])
        for text in ('O-Grade.','0-Grade.','D Grade.','D-Grade'):
            with patch('sp_grade_1149.read',return_value=(text,'verified')):
                self.assertEqual(decode(low,high,'grade'),(None,'grade_grammar'))
        self.assertIsNone(decode(*pair(SP[0]),'grade',expanded=True)[0])
        self.assertIsNone(decode(low,high,'sp',expanded=True)[0])
        changed=high.copy();changed[0,0]=True;low=low.copy();low[0,0]=False
        self.assertIsNone(decode(low,changed,'grade')[0])
