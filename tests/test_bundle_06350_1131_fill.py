"""First live 0.63.50 missing-fill observations and very-low-MP control.

Recorded native digit claims are not ground truth. No inferred colour pixels.
"""
import base64,zlib,hashlib,unittest
import numpy as np
from vitals import _fill_from_mask,paired_endpoint_fraction,compatible_pair

DATA='eNrtmMEKgjAYx6cL5m12DESlJ+hYINit1+noKXfsEPRKPoqPsG4eQiuIDvtPEMma8P1P8jHmfvPnxsYY5d/JFZSExmatI8PdYympQ7PE72toVl6gJBHUa5nsntFbrdM0fz3eSRJS9+PHf9RdDFB3+Va33hxJXefV5RWqW6C6cuQLgh+oG6K6PqorKlS36Ft1G1p1Z6CuRnVPFnUrd9WNUF2uUF2N6p561BWcS9/nE6ibVCwzJ7xZCHO4HVMaQWMA9eGHLNWhQdASvuhS1uMI+E0l6Idn9pa7AroaCypu5wT9sICmXwWVg0CDzhxat7vWk64VpC6pO1N1KZSfXWFQKJRnIsvGhLc8zHLLE1v2bssBpMCS7Yg9fm/hw3rLZg8qLMc0d0G9gaAPFkPITA=='
META=[('hp',(67,582),None,None),('hp',(81,582),None,None),
      ('hp',(97,582),None,None),('hp',(106,582),None,None),
      ('mp',(43,226),None,29),('mp',(42,226),None,29),
      ('mp',(2,226),None,None),('mp',(2,226),None,None),
      ('mp',(7,226),5,None)]

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=699*len(META) or hashlib.sha256(raw).hexdigest()!='9d489dfa0cb8ba3d2d1eed9447b00cdb06ead7b9035ba39c6e290415b0fdedae':
        raise ValueError('1131 fill fixture integrity')
    for i,(kind,pair,prod,endpoint) in enumerate(META):
        masks=tuple(np.unpackbits(np.frombuffer(raw[i*699+j:i*699+j+233],np.uint8),count=1860).reshape(12,155).astype(bool) for j in (0,233,466))
        if any(np.any(a&~b) for a,b in zip(masks,masks[1:])):raise ValueError('threshold nesting')
        yield kind,pair,prod,endpoint,masks

class Bundle1131FillTests(unittest.TestCase):
    def test_near_empty_and_weak_anchor_abstentions_are_preserved(self):
        for kind,pair,prod,endpoint,masks in cases():
            with self.subTest(kind=kind,pair=pair):
                production=_fill_from_mask(masks[0])
                self.assertEqual(production,None if prod is None else prod/155)
                candidate,reason=paired_endpoint_fraction(*masks[:2])
                self.assertEqual(candidate,None if endpoint is None else endpoint/155)
                if endpoint is None:
                    self.assertEqual(reason,'weak_anchor')
                else:
                    self.assertTrue(compatible_pair(pair,candidate))
                if prod is not None:self.assertTrue(compatible_pair(pair,production))

    def test_relaxing_colour_alone_cannot_resolve_recorded_weak_anchors(self):
        for kind,pair,prod,endpoint,masks in cases():
            if prod is not None or endpoint is not None:continue
            with self.subTest(kind=kind,pair=pair):
                self.assertFalse(masks[0].any())
                self.assertFalse(compatible_pair(pair,_fill_from_mask(masks[2])))
