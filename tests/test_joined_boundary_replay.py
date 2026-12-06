import unittest
import numpy as np
from joined_boundary_replay import unique_path,compare_paths,run


def index(*entries):
    result={}
    for part,label in entries:
        result.setdefault(part.shape[1],{}).setdefault(np.packbits(part).tobytes(),set()).add(label)
    return result


class JoinedBoundaryTests(unittest.TestCase):
    def test_single_column_contraction_requires_exact_unique_group_paths(self):
        low=np.zeros((9,4),bool)
        low[:,0]=True;low[0,1]=True;low[:,3]=True
        high=low.copy();high[:,1]=False
        a=index((low[:,:2],'ow'),(low[:,3:],'z'))
        # Make the final group's shape distinct from the first.
        low[-1,3]=False;high[-1,3]=False
        a=index((low[:,:2],'ow'),(low[:,3:],'z'))
        b=index((high[:,:1],'ow'),(high[:,3:],'z'))
        def lookup(p,t,h):return a if t==180 else b
        self.assertEqual(compare_paths(low,high,'adena',lookup),('owz','one_column_shift'))
        # A second exact path with the very same spelling is still ambiguous.
        a.update(index((low,'owz')))
        self.assertIsNone(unique_path(low,a))
        self.assertEqual(compare_paths(low,high,'adena',lookup),(None,'missing_or_ambiguous_path'))

    def test_group_label_conflict_and_non_nested_masks_reject(self):
        low=np.zeros((9,4),bool);low[:,0]=True;low[0,1]=True;low[:-1,3]=True
        high=low.copy();high[:,1]=False
        a=index((low[:,:2],'ow'),(low[:,3:],'z'))
        b=index((high[:,:1],'ov'),(high[:,3:],'z'))
        def lookup(p,t,h):return a if t==180 else b
        self.assertEqual(compare_paths(low,high,'adena',lookup),(None,'group_conflict'))
        high[1,2]=True
        self.assertEqual(compare_paths(low,high,'adena',lookup),(None,'non_nested'))

    def test_recorded_word_comparison_never_invents_spelling(self):
        rows=run()
        self.assertGreaterEqual(len(rows),10)
        for row in rows:
            self.assertIn(row['candidate'],(None,row['expected']),row)
            self.assertIn(row['strict'],(None,row['expected']),row)
        print('JOINED BOUNDARY COMPARISON:',rows)
