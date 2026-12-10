"""Foreground-only fixtures from 0.63.57; no original RGB or session data."""
import base64,zlib,unittest
import numpy as np
from glyph_core import unpack_mask
from target_pairs_06357 import analyze
from observed_target_pairs import analyze as old_target
from observed_glyph_pairs import build_pair_index
from paired_glyphs import decode_observed_masks
from vital_observed_pairs import compare
from vital_digits import decode
from reward_digit_audit import inspect_observed_fields
from test_06357_final_evidence import fixture
from test_06356_final_evidence import masks

TARGETS={
551:('eJxjYKAMMCkwTOw4AmSwJID5QgwsAmoOQIYKRH7Bw6cHjSzPdVoWgLlsDBNVOIQ0Ok5pQqQtbDoVgua7XxH0AHMZk1Q8GWY0KfR0OYD5nIJKHjxHBNlSgiDKXSo+OTjJtU+WmUChs4kAAIsUGDU=','eJxjYKAMMCkwTOwAMVgSwHwhBhYBNhBDBSK/4OGTg0KWfo2WBmAuG8NEFQ4hjY5DnBBpDZlOBQd59yuCHmAuo5KKJ8OEJoWWLgcwn1NQyYPniCBTihBEuUvGJQcnmXYBmQkUOpsIAADchBP1'),
560:('eJxjYKAMMCkwTOw4AmSwJID5QgwsAmoOQIYKRH7Bw6cPjSzPdVoWgLlsDBNVOIQ0uk5pQqQtbDoVgua7XxP0AHMZk1Q8GSY0KfR0OYD5nIJKHjxHBNlSgiDKXSo+OTjJtU+WmUChs4kAAKAsGFE=','eJxjYKAMMCkwTOxoADJYEsB8IQYWATYQQwUiv+Dh04NGln6NlgVgLhvDRBUOIY2OQ5wQaQ2ZTgUHefcrgh5gLqOSiifDhCaFli4HMJ9TUMmD44ggU4oQRLlLxiUHJ5l2AZkJFDqbCAAAiOsU0g=='),
562:('eJxjYKAMMCkwTOw4AmSwJID5QgwsAmoOQIYKRH7Bw6cHjSzPdVoWgLlsDBNVOIQ0Ok5pQqQtbDoVgua7XxH0AHMZk1Q8GSY0KfR0OYD5nIJKHjxHBNlSgiDKXSo+OTjJtU+WmUChs4kAAIbcGC0=','eJxjYKAMMCkwTOwAMVgSwHwhBhYBNhBDBSK/4OGTg0KWfo2WBWAuG8NEFQ4hjY5DnBBpDZlOBQZ59wuCHmAuI5OKJ8OEJoWWLgcwn1NQyYPniCBTihBEuUvGJQcnmXYBmQkUOpsIAADPVBPR'),
}
HP=('0000000000000000000000000000000000000000000000000000000000e0f0e0202020e0000000000011101902040411000000000000110108208080100000000000021e10820e0e06000000000000401108411110100000000000080110841111010000000000010110904191911000000000001f0e060c0e0e0e000000000000000000000000000000000000000000000000000000000000',
    '0000000000000000000000000000000000000000000000000000000000e0e06000202000000000000011100902040411000000000000110108208080100000000000021e10820e0e02000000000000401108411110100000000000080110841111010000000000010110904111111000000000001f0e06000e0e0e000000000000000000000000000000000000000000000000000000000000')

def target(i):
    return tuple(unpack_mask(zlib.decompress(base64.b64decode(s)),18,125) for s in TARGETS[i])

def hp():
    return tuple(unpack_mask(bytes.fromhex(s),12,100) for s in HP)

class TargetVitalPairTests(unittest.TestCase):
    def test_target_cohorts_are_separate(self):
        for i,expected in ((551,[True,True,True]),(560,[False,True,True]),(562,[False,False,True])):
            pair=target(i)
            self.assertIsNone(old_target(pair,'geometry_verified',temporal=True)['candidate'])
            for mode,match in zip(({},dict(expanded=True),dict(reviewed=True)),expected):
                self.assertEqual(analyze(pair,'geometry_verified',**mode)['candidate'],'Kadif Werewolf' if match else None)

    def test_target_old_profile_and_unknown_mutation(self):
        pair=masks('target275',(18,125))
        self.assertEqual(analyze(pair,'geometry_verified',reviewed=True)['candidate'],'Ol Mahum Guerilla')
        lo,hi=target(551);hi[4,18]=False
        self.assertIsNone(analyze((lo,hi),'geometry_verified',reviewed=True)['candidate'])
        self.assertIsNone(analyze(None,'empty',reviewed=True)['candidate'])
        hi=lo.copy();hi[0,0]=True
        self.assertEqual(analyze((lo,hi),'geometry_verified',reviewed=True)['reason'],'non_nested')

    def test_weak_boundary_option_is_scoped(self):
        rec=[('f',8,4,'34e44444','34644444')]
        with self.assertRaises(ValueError):build_pair_index(rec,8)
        with self.assertRaises(ValueError):build_pair_index(rec,10,allow_weak_high_edges=True)
        a,b,pairs=build_pair_index(rec,8,allow_weak_high_edges=True)
        lo,hi=(unpack_mask(bytes.fromhex(v),8,4) for v in rec[0][3:])
        lookup=lambda p,t,h:a if t==160 else b
        self.assertEqual(decode_observed_masks(lo,hi,'target',2,lookup,pairs,thresholds=(160,190),weak_edges=True),('f','verified'))
        self.assertIsNone(decode_observed_masks(lo,hi,'target',2,lookup,pairs,thresholds=(160,190))[0])
        self.assertIsNone(decode_observed_masks(lo,hi,'item',2,lookup,pairs,thresholds=(160,190),weak_edges=True)[0])

    def test_exact_hp_pair_and_unchanged_fill_gate(self):
        lo,hi=hp()
        self.assertEqual(decode(lo,140),(250,663));self.assertIsNone(decode(hi,175))
        r=compare(lo,hi,58/155)
        self.assertEqual(r['candidate'],(250,663));self.assertEqual(r['witnesses'],1)
        self.assertIsNone(r['baseline']);self.assertTrue(r['candidate_compatible'])
        self.assertFalse(compare(lo,hi,.8)['candidate_compatible'])
        self.assertFalse(compare(lo,hi,None)['candidate_compatible'])

    def test_hp_requires_exact_aligned_witness(self):
        lo,hi=hp();hi[3,79]=False
        self.assertIsNone(compare(lo,hi,58/155)['candidate'])
        lo,hi=hp();hi[0,0]=True
        self.assertEqual(compare(lo,hi)['reason'],'non_nested')
        lo,hi=hp();lo[0,0]=True
        self.assertEqual(compare(lo,hi)['reason'],'low_unverified')

    def test_expanded_numeric_audit_is_opt_in(self):
        _,pair=fixture(26)
        old=inspect_observed_fields(pair,'adena')['fields'][0]
        self.assertNotIn('expanded_06357',old)
        new=inspect_observed_fields(pair,'adena',latest=True)['fields'][0]
        self.assertEqual(new['expanded_06357']['value'],434)
        self.assertIsNone(new['temporal']['value'])

if __name__=='__main__':unittest.main()
