"""Archive glyph experiment: keep evidence and validation paths separate."""
import unittest
import numpy as np
from historical_glyph_evidence import OBSERVATIONS,VALIDATION
from historical_glyph_replay import overlay_indexes,run_historical_overlay,validation_rows
from paired_glyphs import profile_index,paired_word

class HistoricalGlyphTests(unittest.TestCase):
    def test_observations_have_nested_intact_masks_and_all_digits(self):
        self.assertEqual(set('0123456789')-set(x[1] for x in OBSERVATIONS),set())
        seen=set()
        for source,label,h,w,lo,hi in OBSERVATIONS:
            self.assertNotIn((label,h,w,lo,hi),seen)
            seen.add((label,h,w,lo,hi))
            self.assertLess(source,'20261204')
            a,b=(np.unpackbits(np.frombuffer(bytes.fromhex(v),np.uint8),count=h*w).reshape(h,w).astype(bool) for v in (lo,hi))
            self.assertFalse(np.any(b & ~a))
            self.assertTrue(a[:,0].any() and a[:,-1].any() and b[:,0].any() and b[:,-1].any())
    def test_overlay_copies_base_and_reports_competitors(self):
        original=profile_index('xp',235,12)
        snapshot={w:{k:frozenset(v) for k,v in bucket.items()} for w,bucket in original.items()}
        indexes,stats=overlay_indexes()
        for key,details in stats.items():
            self.assertGreaterEqual(details['new_shapes'],0)
            self.assertGreaterEqual(details['ambiguous_after'],details['ambiguous_before'])
        self.assertEqual(original,snapshot)
        self.assertIsNot(indexes[('xp',235,12)],original)
        self.assertEqual(profile_index('xp',235,12),snapshot)
    def test_later_validation_rows_are_distinct_and_comparison_only(self):
        from chat_native import colour_mask
        rows=list(validation_rows())
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0][3],(99,))
        self.assertEqual(len({r[2].tobytes() for r in rows}),5)
        report=run_historical_overlay()
        self.assertEqual(report['validation_rows'],5)
        self.assertEqual(sum(report['baseline_outcomes'].values()),5)
        self.assertEqual(sum(report['overlay_outcomes'].values()),5)
        self.assertEqual(report['baseline']['row-03'],report['overlay']['row-03'])
        self.assertEqual(run_historical_overlay(),report)
