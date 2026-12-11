import json
import unittest
from unittest.mock import patch
import numpy as np
from glyph_frontier import segmentation_frontier
from glyph_core import distinct_spellings
from glyph_failure_audit import threshold_failure


def fixture():
    known=np.ones((9,1),bool)
    unknown=np.zeros((9,2),bool);unknown[4,:]=True
    gap=np.zeros((9,2),bool)
    mask=np.concatenate((known,gap,unknown,gap,known),axis=1)
    return mask,{1:{np.packbits(known).tobytes():{'private'}}}


class GlyphFrontierTests(unittest.TestCase):
    def test_missing_interior_localizes_without_guessing_letters(self):
        mask,index=fixture()
        self.assertEqual(distinct_spellings(mask,index),())
        report=segmentation_frontier(mask,index)
        self.assertEqual(report['status'],'unresolved')
        self.assertEqual(report['reachable_prefix_boundary'],3)
        self.assertEqual(report['reachable_suffix_boundary'],7)
        self.assertEqual(report['unresolved_interval'],[3,7])
        self.assertNotIn('private',json.dumps(report))

    def test_ambiguous_labels_are_reachable_but_not_verified(self):
        mask=np.ones((9,1),bool)
        index={1:{np.packbits(mask).tobytes():{'A','B'}}}
        self.assertEqual(len(distinct_spellings(mask,index)),2)
        report=segmentation_frontier(mask,index)
        self.assertEqual(report['status'],'complete_path')
        self.assertIsNone(report['unresolved_interval'])

    def test_gap_policy_matches_full_spelling_search(self):
        group=np.ones((9,1),bool)
        mask=np.concatenate((group,np.zeros((9,4),bool),group),axis=1)
        index={1:{np.packbits(group).tobytes():{'1'}}}
        self.assertEqual(segmentation_frontier(mask,index,max_gap=3)['status'],'unresolved')
        self.assertEqual(segmentation_frontier(mask,index,max_gap=4)['status'],'complete_path')
        self.assertEqual(distinct_spellings(mask,index,max_gap=4),('11',))

    def test_reachability_matches_exact_search_across_small_masks(self):
        from itertools import product
        for bits in product((False,True),repeat=5):
            if not bits[0] or not bits[-1]:continue
            mask=np.tile(np.array(bits,bool),(9,1))
            index={}
            for w in (1,2,3):
                for start in range(mask.shape[1]-w+1):
                    part=mask[:,start:start+w]
                    if part[:,0].any() and part[:,-1].any():
                        index.setdefault(w,{})[np.packbits(part).tobytes()]={'x'}
            for gap in (3,4):
                self.assertEqual(segmentation_frontier(mask,index,max_gap=gap)['status']=='complete_path',
                                 bool(distinct_spellings(mask,index,max_gap=gap)))

    def test_only_missing_thresholds_are_localized(self):
        mask,index=fixture()
        full={mask.shape[1]:{np.packbits(mask).tobytes():{'private'}}}
        with patch('glyph_failure_audit.profile_index',side_effect=[index,full]):
            report=threshold_failure(mask,mask,'item',localize=True)
        self.assertEqual(report['low'],'missing')
        self.assertEqual(report['high'],'unique')
        self.assertEqual(set(report['frontier']),{'low'})
        self.assertNotIn('private',json.dumps(report))
        with patch('glyph_failure_audit.profile_index',side_effect=[index,full]):
            self.assertNotIn('frontier',threshold_failure(mask,mask,'item'))

    def test_invalid_geometry_and_boundary_do_not_consult_indexes(self):
        self.assertEqual(segmentation_frontier(np.ones((8,2),bool),{}),dict(status='geometry'))
        self.assertEqual(segmentation_frontier(np.ones((9,129),bool),{}),dict(status='geometry'))
        self.assertEqual(segmentation_frontier(np.zeros((9,2),bool),{}),dict(status='boundary'))
        self.assertEqual(segmentation_frontier(np.ones((9,2),bool),{},max_gap=True),dict(status='geometry'))


if __name__=='__main__':unittest.main()
