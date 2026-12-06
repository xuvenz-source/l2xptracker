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
