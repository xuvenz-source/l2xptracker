"""Exact observed-pair gap classification and narrowly scoped HP research."""
import base64,zlib,unittest
import numpy as np
from glyph_core import unpack_mask
from numeric_pair_gap_audit import inspect_field
from observed_numeric_pairs import decode_field,coverage_summary
from vital_dim_band_replay import dim_band

# 0.63.57 missing-fill HP 140/663, original packed colour masks only.
FILL=('eJxjYBjqAAAAwgAB', 'eJxjYBgUgPEPg/wfNDH7Bub/DahC7B8Y6j+gKQMA8zAGwA==', 'eJxjYMAAHJhCRAImLGL/GRr+ownJPxSQf4AqxPwnwf4PmrL6Bub/UwTlGBkaGEFcEw5Dhf4PDPX/////YSMhUSEhIQ9k/v8AAB1gFxc=')

def fill():
    return tuple(unpack_mask(zlib.decompress(base64.b64decode(s)),10,155) for s in FILL)


def glyph(bits,w):return unpack_mask(bytes.fromhex(bits),9,w)


def number(records):
    return tuple(np.concatenate([part for i,(w,lo,hi) in enumerate(records)
                    for part in ([np.zeros((9,2),bool)] if i else [])+[glyph((lo,hi)[k],w)]],axis=1)
                 for k in (0,1))

class PairGapTests(unittest.TestCase):
    def test_missing_pair_is_not_unknown_character(self):
        pair=number([(5,'7042111198f8','7042111190f8'),(5,'7042111198f8','7042111190f8'),
                     (5,'746387463170','746387463170')])
        a=inspect_field(*pair,'adena')
        self.assertEqual(a['counts'],{'unwitnessed_pair':2,'witnessed':1})
        self.assertIsNone(a['candidate'])
        self.assertEqual(a['runs'][0]['low_labels'],['2'])
        self.assertEqual(a['runs'][0]['high_labels'],['2'])
        self.assertEqual(inspect_field(*pair,'adena',reviewed=True)['candidate'],228)
        self.assertIsNone(decode_field(*pair,'adena',latest=True)[0])

    def test_reviewed_pairs_do_not_mutate_older_modes(self):
        for w,lo,hi,n in ((5,'74a318c63270','74a318c63270',0),
                           (6,'72286185f00270','72286185f00270',9)):
            pair=number([(4,'2e222222f0','2e222222f0'),(w,lo,hi)])
            self.assertEqual(decode_field(*pair,'adena',reviewed=True),(10+n,'verified'))
            self.assertIsNone(decode_field(*pair,'adena',latest=True)[0])
        rows={r['mode']:r for r in coverage_summary()['profiles'] if r['field']=='adena'}
        self.assertEqual(rows['reviewed_06357']['distinct_pairs'],rows['expanded_06357']['distinct_pairs']+3)

    def test_invalid_geometry_and_unknown_shapes(self):
        lo,hi=glyph('7042111198f8',5),glyph('7042111190f8',5)
        bad=hi.copy();bad[~lo]=True
        self.assertEqual(inspect_field(lo,bad,'adena')['status'],'non_nested')
        unknown=np.ones((9,3),bool)
        self.assertEqual(inspect_field(unknown,unknown,'adena')['counts'],{'unknown_threshold_shape':1})
        self.assertEqual(inspect_field(lo[:8],hi[:8],'adena')['status'],'geometry')

class DimBandTests(unittest.TestCase):
    def test_exact_dim_band_and_scope(self):
        p,m,r=fill()
        self.assertEqual(dim_band(p,m,r,'hp'),(33/155,'candidate'))
        self.assertEqual(dim_band(p,m,r,'mp'),(None,'geometry'))
        self.assertEqual(dim_band(p[:9],m[:9],r[:9],'hp'),(None,'geometry'))
        p[7,2]=True
        self.assertEqual(dim_band(p,m,r,'hp'),(None,'production_present'))

    def test_noise_and_mask_disagreement_abstain(self):
        p,m,r=fill();r[6,90]=True
        self.assertEqual(dim_band(p,m,r,'hp'),(None,'relaxed_disagreement'))
        p,m,r=fill();m[7,140]=r[7,140]=True
        self.assertEqual(dim_band(p,m,r,'hp'),(None,'moderate_band'))
        p,m,r=fill();r[7,2]=False
        self.assertEqual(dim_band(p,m,r,'hp'),(None,'non_nested'))

if __name__=='__main__':unittest.main()
