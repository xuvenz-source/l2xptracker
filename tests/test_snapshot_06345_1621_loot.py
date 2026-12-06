"""Snapshot suffix fixtures and strict quantity safeguards."""
import unittest
from unittest.mock import patch
import numpy as np
from paired_glyphs import _paired_packed
from snapshot_06345_1621_loot_replay import cases,suffix_details,run_snapshot_loot

class SnapshotLootTests(unittest.TestCase):
    def test_visual_labels_and_distinct_pairs(self):
        rows=list(cases())
        self.assertEqual([(n,p,label) for n,p,label,_,_ in rows],[
            (1,'item',(82,'Wooden Arrow.')),(2,'item',(3,'Varnish.')),
            (3,'adena',(45,'Wooden Arrow.')),(17,'item',(4,'Varnish.')),
            (20,'item',(113,'Wooden Arrow.'))])
        self.assertEqual(len({(p,a.shape,a.tobytes(),b.tobytes()) for _,p,_,a,b in rows}),5)

    def test_strict_amount_never_uses_contextual_recovery(self):
        _,p,_,lo,hi=next(cases())
        with patch('paired_glyphs.paired_word_details',return_value=(None,'no_common_segmentation')) as numeric,patch('snapshot_06345_1621_loot_replay.contextual_details',side_effect=[('Wooden','strict'),('Arrow.','strict')]) as context:
            result=suffix_details(lo,hi,p,alternate=True)
            self.assertEqual(result[:3],(None,None,'number_unverified'))
            numeric.assert_called_once()
            self.assertEqual(context.call_count,2)

    def test_conflicting_word_geometry_cannot_produce_complete_suffix(self):
        _,p,_,lo,hi=list(cases())[-1]
        with patch('snapshot_06345_1621_loot_replay.contextual_details') as context:
            result=suffix_details(lo,hi,p,alternate=True)
            self.assertIsNone(result[0])
            self.assertEqual(result[2],'word_bounds')
            context.assert_not_called()

    def test_replay_counts_and_cache_isolation(self):
        report=run_snapshot_loot()
        self.assertEqual((report['source_rows'],report['distinct_pairs']),(5,5))
        for mode in ('baseline','expanded'):
            r=report[mode]
            self.assertEqual(sum(r['outcomes'].values()),5)
            self.assertEqual(sum(r['amount_outcomes'].values()),5)
            self.assertEqual(r['details'][-1]['reason'],'word_bounds')
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(run_snapshot_loot(),report)
