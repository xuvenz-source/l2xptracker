"""First live dark-colour cohort: both weaker masks see background.

Exact captured comparison masks only. Native claims are not independent
truth; the successful production controls independently veto promoting
the weaker thresholds as ordinary fill estimates.
"""
import base64,zlib,hashlib,unittest
import numpy as np
from vitals import _fill_from_mask,compatible_pair
META=[
('missing','hp',(165,582)),('missing','hp',(163,582)),
('missing','hp',(124,582)),('missing','hp',(117,582)),
('missing','mp',(0,226)),('missing','mp',(0,226)),
('control','hp',(101,582)),('control','hp',(236,582)),
('control','hp',(288,582)),('control','hp',(426,582)),
('control','hp',(464,582)),('control','mp',(16,226)),
('control','mp',(49,226)),('control','mp',(123,226)),
('control','mp',(141,226)),
]
DATA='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'
class DarkColour1413Tests(unittest.TestCase):
    def test_weaker_profiles_are_false_full_under_production_geometry(self):
        raw=zlib.decompress(base64.b64decode(DATA,validate=True))
        self.assertEqual(len(raw),466*len(META))
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'c40308ecbf67a684d53451f45347d37eee71955537d6873dbfc9490036f5246c')
        for i,(cohort,kind,pair) in enumerate(META):
            with self.subTest(cohort=cohort,kind=kind,pair=pair):
                masks=[np.unpackbits(np.frombuffer(raw[i*466+j:i*466+j+233],np.uint8),count=1860).reshape(12,155).astype(bool) for j in (0,233)]
                self.assertFalse(np.any(masks[0]&~masks[1]))
                for mask in masks:
                    fraction=_fill_from_mask(mask)
                    self.assertIn(fraction,(154/155,1.0))
                    self.assertFalse(compatible_pair(pair,fraction))
