"""Independent-of-numeric fill geometry replay on three retained cohorts."""
import unittest
import numpy as np
from fill_anchor_replay import anchored_band_fraction,run


class FillAnchorReplayTests(unittest.TestCase):
    def test_replay_preserves_successes_and_recovers_selected_misses(self):
        report=run()
        counts={(r['bundle'],r['cohort'],r['metric']):r['count'] for r in report['counts']}
        self.assertEqual(len(report['rows']),51)
        self.assertEqual(counts['1457','success','total'],8)
        self.assertEqual(counts['1457','success','production'],8)
        self.assertEqual(counts['1457','success','anchored'],8)
        for bundle,total,recovered in (('1328',15,6),('1441',17,1),('1457',11,4)):
            self.assertEqual(counts[bundle,'miss','total'],total)
            self.assertEqual(counts[bundle,'miss','production'],0)
            self.assertEqual(counts[bundle,'miss','anchored'],recovered)
        self.assertTrue(all(not r['anchored_compatible'] for r in report['rows'] if r['pair'] in ((36,380),(59,380),(57,380))))
        print('ACTIVE BAND REPLAY:',report['counts'])

    def test_padded_bar_and_structural_vetoes(self):
        mask=np.zeros((12,155),bool)
        mask[2:10,:30]=True
        self.assertEqual(anchored_band_fraction(mask),(30/155,'geometry_accepted'))
        self.assertEqual(anchored_band_fraction(np.zeros_like(mask)),(None,'weak_anchor'))
        weak=mask.copy();weak[:,:8]=False
        self.assertEqual(anchored_band_fraction(weak),(None,'weak_anchor'))
        split=mask.copy();split[5,:8]=False;split[10,:8]=True
        self.assertEqual(anchored_band_fraction(split),(None,'split_anchor'))
        detached=mask.copy();detached[2:10,80:90]=True
        self.assertEqual(anchored_band_fraction(detached),(None,'detached_tail'))
        self.assertEqual(anchored_band_fraction(mask.astype(np.uint8)),(None,'geometry'))

    def test_endpoint_is_not_selected_by_numeric_ratio(self):
        mask=np.zeros((10,153),bool)
        mask[1:9,:40]=True
        self.assertEqual(anchored_band_fraction(mask),(40/153,'geometry_accepted'))
        # Adding low-occupancy ink outside the active band must not move
        # its endpoint, even if it happens to resemble another ratio.
        mask[0,40:150]=True
        mask[-1,40:150]=True
        self.assertEqual(anchored_band_fraction(mask),(40/153,'geometry_accepted'))
