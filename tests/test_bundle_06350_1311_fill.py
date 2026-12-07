"""Final 0.63.50 missing-fill observations and production-compatible controls.
Numeric claims are exact native decodes, not independently verified truth.
"""
import base64,zlib,hashlib,unittest
from collections import Counter
import numpy as np
from vitals import _fill_from_mask,paired_endpoint_fraction,compatible_pair

META=[
('missing','hp',(15,582),None,None,4),
('missing','hp',(29,582),None,None,8),
('missing','hp',(142,582),None,None,38),
('missing','hp',(119,582),None,None,None),
('missing','mp',(42,226),None,29,29),
('missing','mp',(38,226),None,26,None),
('missing','mp',(40,226),None,27,None),
('missing','mp',(43,226),None,29,29),
('control','hp',(81,582),18,22,22),
('control','hp',(224,582),58,58,59),
('control','hp',(287,582),75,76,76),
('control','hp',(421,582),106,112,112),
('control','hp',(516,582),137,137,137),
('control','mp',(27,226),18,18,18),
('control','mp',(78,226),53,53,53),
('control','mp',(92,226),62,63,63),
('control','mp',(150,226),98,98,98),
('control','mp',(213,226),146,146,146),
]
DATA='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'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=699*len(META) or hashlib.sha256(raw).hexdigest()!='48bc84539dcb9636dffe56cc528659e3dad5bacd65d04542d65d48c1bac7f4f3':
        raise ValueError('1311 fill mask integrity')
    for i,(category,kind,pair,production,endpoint,relaxed) in enumerate(META):
        masks=tuple(np.unpackbits(np.frombuffer(raw[i*699+j:i*699+j+233],np.uint8),count=1860).reshape(12,155).astype(bool) for j in (0,233,466))
        if any(np.any(a&~b) for a,b in zip(masks,masks[1:])):raise ValueError('Threshold nesting')
        yield category,kind,pair,production,endpoint,relaxed,masks

def fraction(end):
    return None if end is None else end/155

class Bundle1311FillTests(unittest.TestCase):
    def test_current_endpoint_and_production_replay(self):
        counts=Counter()
        for category,kind,pair,production,endpoint,relaxed,masks in cases():
            with self.subTest(kind=kind,pair=pair):
                actual=_fill_from_mask(masks[0])
                self.assertEqual(actual,fraction(production))
                candidate,reason=paired_endpoint_fraction(*masks[:2])
                self.assertEqual(candidate,fraction(endpoint))
                if category=='control':
                    self.assertTrue(compatible_pair(pair,actual))
                    self.assertTrue(compatible_pair(pair,candidate))
                    counts['control']+=1
                elif kind=='hp':
                    self.assertIsNone(candidate)
                    self.assertEqual(reason,'weak_anchor')
                    counts['hp_abstained']+=1
                else:
                    self.assertTrue(compatible_pair(pair,candidate))
                    counts['mp_recovered']+=1
        self.assertEqual(dict(counts),dict(control=10,hp_abstained=4,mp_recovered=4))

    def test_relaxed_hp_hypothesis_is_not_a_live_recovery(self):
        compatible=0
        for category,kind,pair,production,endpoint,relaxed,masks in cases():
            if category!='missing' or kind!='hp':continue
            self.assertIsNone(_fill_from_mask(masks[0]))
            self.assertIsNone(paired_endpoint_fraction(*masks[:2])[0])
            observed=_fill_from_mask(masks[2])
            self.assertEqual(observed,fraction(relaxed))
            compatible+=int(compatible_pair(pair,observed))
        self.assertEqual(compatible,3)
