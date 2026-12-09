import unittest
from unittest.mock import patch
import numpy as np
from glyph_core import distinct_spellings
from numeric_threshold_audit import numeric_threshold_audit
from test_reviewed_06354_1716_foregrounds import cases
from contextual_glyph_replay import reward_details

class NumericThresholdAuditTests(unittest.TestCase):
    def test_explicit_numeric_gap_does_not_relax_word_default(self):
        glyph=np.ones((9,2),bool)
        mask=np.concatenate((glyph,np.zeros((9,4),bool),glyph),axis=1)
        index={2:{np.packbits(glyph).tobytes():{'8'}}}
        self.assertEqual(distinct_spellings(mask,index),())
        self.assertEqual(distinct_spellings(mask,index,max_gap=4),('88',))
        for invalid in (True,0,5,None):
            self.assertEqual(distinct_spellings(mask,index,max_gap=invalid),())

    def test_independent_bounds_and_reference_only_scoring(self):
        low=np.ones((9,40),bool);high=low.copy()
        lo=[(0,3),(7,10),(14,17),(21,26),(30,33)]
        hi=[(0,3),(7,10),(14,17),(21,25),(30,33)]
        for reads,states in (
            ([('89',),('89',)],('correct','correct','agree')),
            ([('69',),('89',)],('wrong','correct','conflict')),
            ([('69',),('69',)],('wrong','wrong','agree')),
            ([('89','69'),('89',)],('ambiguous','correct','not_comparable')),
            ([(),('89',)],('missing','correct','not_comparable')),
            ([('089',),('8a',)],('non_numeric','non_numeric','not_comparable')),
        ):
            with patch('numeric_threshold_audit._reward_bodies',return_value=((low,high),'bodies_verified')),patch(
                'numeric_threshold_audit.word_layouts',side_effect=[[lo],[hi]]),patch(
                'numeric_threshold_audit.profile_index',return_value={}),patch(
                'numeric_threshold_audit.distinct_spellings',side_effect=reads) as search:
                result=numeric_threshold_audit(low,'adena',(89,))
                self.assertEqual(result,dict(status='word_bounds',positions=[dict(position=3,status='compared',
                    bounds='different',**dict(zip(('low','high','relation'),states)))]))
                self.assertEqual([c.args[0].shape for c in search.call_args_list],[(9,5),(9,4)])
                self.assertTrue(all(c.kwargs['max_gap']==4 for c in search.call_args_list))

    def test_geometry_abstentions_skip_independent_reader(self):
        low=np.ones((9,40),bool)
        spans=[(0,3),(7,10),(14,17),(21,24),(30,33)]
        disjoint=list(spans);disjoint[3]=(25,28)
        for layouts,expected in (([[],[spans]],dict(status='word_layout',positions=[])),
             ([[spans,disjoint],[spans]],dict(status='ambiguous_word_layout',positions=[])),
             ([[spans],[disjoint]],dict(status='word_bounds',positions=[dict(position=3,status='disjoint_bounds')]))):
            with patch('numeric_threshold_audit._reward_bodies',return_value=((low,low),'bodies_verified')),patch(
                'numeric_threshold_audit.word_layouts',side_effect=layouts),patch('numeric_threshold_audit.distinct_spellings') as search:
                self.assertEqual(numeric_threshold_audit(low,'adena',(89,)),expected)
                search.assert_not_called()

    def test_captured_numeric_failures_remain_non_authorizing(self):
        seen=[]
        for index,event,row,_,_ in cases():
            if event[0]!='adena':continue
            target=(event[3],)
            before=reward_details(row,'adena')
            result=numeric_threshold_audit(row,'adena',target)
            self.assertEqual(reward_details(row,'adena'),before)
            self.assertEqual(result['status'],'layout_verified')
            self.assertEqual(len(result['positions']),1)
            self.assertEqual(result['positions'][0]['position'],3)
            if index in (2,5,16,25):self.assertEqual(before[0],target)
            else:self.assertIsNone(before[0])
            print('1716 independent numeric',index,result)
            seen.append(index)
        self.assertEqual(seen,[1,2,3,4,5,6,16,25])
