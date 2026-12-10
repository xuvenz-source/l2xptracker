"""Visually reviewed foreground only, 0.63.58 10:53 bundle."""
import base64,zlib,unittest
import numpy as np
from unittest.mock import patch
from glyph_core import unpack_mask
from verified_rewards_06330 import recognise,PAIRS
from observed_glyph_pairs import build_pair_index
from paired_glyphs import decode_observed_masks
from adena_digits_1053 import RECORDS,decode,index

FIXTURES={
    1:(9,157,"eJxrYGBQYACCJgYHBiZ2IMOCgUmBgREkxCIAJASABJMAAxOPCzefkwGb7nOhg+0NXYYJCiIJAUIKLhwMDpwsLBOZXFgcPBqZGho5ApkUPJVYNBaodAopKCm6cIi4cDh1CAo5flB05VTxn8goyKXgsPiBk4hDpwAHI5dGp5JDB0dHIBOjABOjEotHDwPDBBdPARYHF5YODg9GAYMLSiYMDyQezvJol2JXOOJg4XgCAN4PIzE=","eJxrYGBQYACCJgYHBiZ2IEOCgUmBgREkxCIAJASABBMQ87hw8zkYsOk+FzrY3tBlmKAgkhDApODCweDAyMIykYmFxYGjkamhkSOQScFTgUVjgUonk4KSoguHiAOHU4egEOMHRVdOFf+JjIJcCg6LHziJOHQKcDByaXQqOXRwdAQyMQowMSixePQALXTxFGBxcGHp4PBgFDC4oGTCcEDi4SyPNil2hSMOFo4dAFzPIT0="),
    3:(9,151,"eJxrYGBQYACCJgYHBiYOBQYmRoYOBiCbgYGRBUiAMAMTg8IRhw1PlBmS7hXqSFQIyoR2PG108GgUUGBkUBEQcuEQUGLpmMTRyBHIpOCpwKKxQKVTSIGBU1BFkElgEYvLhBqOQCdP4ScOAZOU3JVYFF04JjI0CCzqmKTC0bBIxaXRhYOlQ1DJgIHJUVDFQZChxaOTqVPA4IKSCcMDiYezPNqlGNkmClkKAQDAHyVO","eJwVhjEKwjAYRr/EIL9bUpciDjFkcHCo4OAYJaAdO3gBb+Du0IpIOrajk/QEHsHBA3gCQaj3sD54j5cDGh0nOHDS4AwB3QNMdPkLDjzdve1h/z7M4qUc78K3cFRIzSBk5EkaEWoqKOM61WJ6syXXGCiruGyEz4+UrdNh61xtNkZMPFXIZRNqS3ljfeEJQZkEWCnrFM7bkpcyeZkFHvHnur2MWL+K5tEPR/4kDg=="),
    5:(9,169,"eJxrY2BQYACCJgYHBibmdj5GhgYGBiUGBgGQoCMQMzIkeDYecGBgkJJx4eZzKuCzfS50uL1BQMVh4eNuPlZJJRaHSSk8kx08hdUcOIQdAierODRzBDIpnFRi0ViQ0imkwCHwwAVIHWjRaBRWmc8kEjjJ5acAj0SHnctP4QVOIg6dgh2MXBqdSg4dPBIugkoOnQKKkxJcOo4xnDRxmWjgwiOhJhBo4DJToOKDkk3iA5uPszz65djP93Go9yvZNAAAEwcyug==","eJxrY2BQYACCJgYHBibmdj5GhgYGBiUGBgGQoCMQMzIoeDQecGBgkJJx4eZzKuDTfS50uL1BQMVh4eNuPlZJJRaHSS48kx08hVQcOIQdAoVVHBo5ApkUTiqxaCxQ6RRS4BB44AKkDrRoNAqrzGcSCZzk8lOAQ6DDzuWnsIKTiEOnYAcjl0ankkMHj4SLoJJDp4DiJAWXjiMMJ1VcJiq48EgoMQQquHQKFFxQMkl8YPFxlke/HPv5Pg61fiWTBgBGHTAl"),
}
def pair(i):
    h,w,*values=FIXTURES[i]
    return tuple(unpack_mask(zlib.decompress(base64.b64decode(v)),h,w) for v in values)

def row(i):
    lo,hi=pair(i);h,w=lo.shape
    rgb=np.zeros((18,345,3),np.uint8)
    crop=rgb[5:5+h,23:23+w]
    crop[lo]=(185,185,0) if i==5 else (0,240,0)
    crop[hi]=(255,255,0) if i==5 else (0,255,0)
    return rgb

class Reviewed1053Tests(unittest.TestCase):
    def test_exact_live_witnesses_and_mutation(self):
        for i,p,text in ((1,'item','You have obtained Iron Ore.'),(3,'item','You have obtained Varnish.'),(5,'adena','You have obtained 228 Adena.')):
            rgb=row(i)
            self.assertEqual(recognise(rgb,p),text)
            rgb[5,23]=0 if rgb[5,23].any() else ((255,255,0) if i==5 else (0,255,0))
            self.assertIsNone(recognise(rgb,p))
            self.assertIsNone(recognise(row(i)[5:],p))

    def test_exact_three_digit_intervals(self):
        lo,hi=pair(5)
        low,high=lo[:,109:128],hi[:,109:128]
        for (a,b),(label,h,w,l,r) in zip(((0,5),(7,12),(14,19)),RECORDS):
            self.assertEqual((w,b-a),(5,5))
            self.assertEqual(np.packbits(low[:,a:b]).tobytes().hex(),l)
            self.assertEqual(np.packbits(high[:,a:b]).tobytes().hex(),r)
        a,b,pairs=build_pair_index(RECORDS,9)
        self.assertEqual(decode_observed_masks(low,high,'adena',4,lambda p,t,h:a if t==180 else b,pairs),('228','verified'))
        result=decode(low,high)
        self.assertIn(result[0],(None,228))
        print('1053 staged Adena field',result)

    def test_reserved_insignia_not_added_as_whole_row(self):
        reserved=('987af53a92fa9dd945cdd535943937698d8e9df0d06cb85e171b9e5a412a8e4c',
                  '76081eb16dbd41987b3f761cc8876a680fca6d978d4df7b3bfc1a54cea72a3a8')
        self.assertFalse(any(k[3] in reserved for k in PAIRS))
