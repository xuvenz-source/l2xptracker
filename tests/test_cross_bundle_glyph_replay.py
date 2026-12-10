"""Cross-bundle glyph research must not become production authority."""
import unittest
from immutable_glyph_index import mutable_index_copy
from paired_glyphs import profile_index
from cross_bundle_glyph_replay import cases,overlay,run


class CrossBundleGlyphReplayTests(unittest.TestCase):
    def test_repeated_gaps_and_held_out_replay(self):
        before={(p,t,h):mutable_index_copy(profile_index(p,t,h)) for p in ('item','consumable')
                for t in (230,250) for h in (9,12)}
        result=run()
        self.assertEqual(len(result['details']),19)
        for variant in result['variants']:
            self.assertGreaterEqual(len({s['bundle'] for s in variant['sources']}),2)
            self.assertGreaterEqual(len({s['digest'] for s in variant['sources']}),2)
            self.assertEqual(len(variant['label']),1)
        counts={}
        for profile in ('item','consumable'):
            rows=[r for r in result['details'] if r['profile']==profile]
            counts[profile]={'rows':len(rows)}
            for mode in ('baseline','expanded','held_out'):
                for row in rows:self.assertIn(row[mode],(None,row['expected']))
                counts[profile][mode]=sum(r[mode]==r['expected'] for r in rows)
            for row in rows:self.assertEqual(row['controls'],[None]*4)
            for mode in ('baseline','expanded','held_out'):
                correct=total=0
                for row in rows:
                    words=row['word_comparison'][mode]
                    if words is None:continue
                    expected=row['expected'].split()
                    self.assertEqual(len(words),len(expected))
                    for actual,witness in zip(words,expected):
                        self.assertIn(actual,(None,witness))
                        correct+=actual==witness;total+=1
                counts[profile][mode+'_words']=(correct,total)
        for key,index in before.items():self.assertEqual(profile_index(*key),index)
        print('CROSS BUNDLE THRESHOLD OVERLAP EXCLUDED:',result['held_out_overlap_excluded'])
        print('CROSS BUNDLE GLYPH VARIANTS:',result['variants'])
        print('CROSS BUNDLE GLYPH REPLAY:',counts)

    def test_single_bundle_and_duplicate_replay_cannot_authorize_overlay(self):
        rows=list(cases())
        for bundle in {r[0] for r in rows}:
            self.assertEqual(overlay([r for r in rows if r[0]==bundle])[1],[])
        one=rows[0]
        alias=('duplicate',*one[1:])
        self.assertEqual(overlay([one,alias])[1],[])


    def test_horizontal_translation_cannot_create_distinct_mask_provenance(self):
        import numpy as np
        from cross_bundle_glyph_replay import layout,row_fingerprint
        for bundle,source,profile,line,row in cases():
            geometry=layout(row,profile)
            if geometry is None:continue
            translated=np.pad(row,((0,0),(7,11),(0,0)))
            shifted=layout(translated,profile)
            self.assertIsNotNone(shifted)
            self.assertEqual(row_fingerprint(geometry),row_fingerprint(shifted))
            self.assertEqual(overlay([(bundle,source,profile,line,row),
                                     ('alias',source,profile,line,translated)])[1],[])

    def test_holdout_rejects_either_threshold_overlap_only_within_profile(self):
        import numpy as np
        from unittest.mock import patch
        from cross_bundle_glyph_replay import held_out_training,row_fingerprint,threshold_fingerprints
        # Synthetic geometries isolate identity logic from the live
        # segmentation grammar. All high masks are subsets of the low.
        lo=np.ones((9,5),dtype=bool)
        hi=lo.copy();hi[2,2]=False
        changed_hi=hi.copy();changed_hi[3,2]=False
        changed_lo=lo.copy();changed_lo[2,2]=False
        other_lo=lo.copy();other_lo[1,1]=False
        other_hi=hi.copy();other_hi[1,1]=False
        base=(lo,hi,[(0,5)])
        low_match=(lo,changed_hi,[(0,5)])
        high_match=(changed_lo,hi,[(0,5)])
        different=(other_lo,other_hi,[(0,5)])
        translated=(np.pad(lo,((0,0),(3,6))),np.pad(hi,((0,0),(3,6))),[(3,8)])
        self.assertNotEqual(row_fingerprint(base),row_fingerprint(low_match))
        self.assertNotEqual(row_fingerprint(base),row_fingerprint(high_match))
        self.assertEqual(threshold_fingerprints(base,'item'),
                         threshold_fingerprints(translated,'item'))
        records=[('earlier',i,'item','fixture',geometry) for i,geometry in
                 enumerate((base,low_match,high_match,different,translated,None))]
        records.append(('earlier',6,'consumable','fixture',base))
        withheld=[('later',0,'item','fixture',base)]
        with patch('cross_bundle_glyph_replay.layout',side_effect=lambda row,profile:row):
            self.assertEqual([r[1] for r in held_out_training(records,withheld)],[3,5,6])
            self.assertEqual([r[1] for r in held_out_training(records,[])],list(range(7)))

    def test_candidate_provenance_requires_independent_thresholds_and_all_conflicts_veto(self):
        from unittest.mock import patch
        from cross_bundle_glyph_replay import independent_sources
        def source(bundle,digest,low,high):
            return (bundle,1,'test',digest,frozenset((('item',230,low),('item',250,high))))
        a=source('A','pair-a','lo-a','hi-a')
        b=source('B','pair-b','lo-a','hi-b')
        c=source('C','pair-c','lo-c','hi-c')
        self.assertFalse(independent_sources([a,b]))
        self.assertTrue(independent_sources([a,b,c]))
        lo,hi=b'\x80\x00',b'\x80\x00'
        good=('item',9,1,'A',lo,hi)
        conflicting=('item',9,1,'B',lo,b'\x00\x00')
        with patch('cross_bundle_glyph_replay.profile_index',return_value={}):
            with patch('cross_bundle_glyph_replay.collect',return_value={good:[a,b]}):
                self.assertEqual(overlay([])[1],[])
            with patch('cross_bundle_glyph_replay.collect',return_value={good:[a,c]}):
                self.assertEqual([x['label'] for x in overlay([])[1]],['A'])
            with patch('cross_bundle_glyph_replay.collect',return_value={good:[a,c],conflicting:[b]}):
                self.assertEqual(overlay([])[1],[])
