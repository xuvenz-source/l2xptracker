"""Cross-bundle glyph research must not become production authority."""
import unittest
from copy import deepcopy
from paired_glyphs import profile_index
from cross_bundle_glyph_replay import cases,overlay,run


class CrossBundleGlyphReplayTests(unittest.TestCase):
    def test_repeated_gaps_and_held_out_replay(self):
        before={(p,t,h):deepcopy(profile_index(p,t,h)) for p in ('item','consumable')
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
