"""Prospective 0.63.51 14:57 UTC masks, selected without changing live policy.
Recorded native claims are comparison evidence, not independently labelled truth.
"""
import base64,hashlib,zlib,unittest
from collections import Counter
import numpy as np
from vital_digits import decode
from vitals import _fill_from_mask,paired_endpoint_fraction,compatible_pair
from replay_vital_evidence import dark_geometry_comparison

META=[
('missing','hp',(137,582),5,None,None,'weak_anchor'),
('missing','hp',(67,582),5,None,None,'weak_anchor'),
('missing','hp',None,5,None,None,'weak_anchor'),
('missing','mp',(43,226),3,None,29/155,'candidate'),
('missing','mp',None,5,None,None,'weak_anchor'),
('control','hp',(293,582),5,74/155,None,'endpoint_disagreement'),
('control','hp',(622,622),5,154/155,154/155,'candidate'),
('control','mp',(239,239),5,154/155,154/155,'candidate'),
]
DATA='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'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=11654 or hashlib.sha256(raw).hexdigest()!='2854ef189925db2942464fcdc2d75d2ef019d80d9310e383115e7c1680368996':
        raise ValueError('1457 mask integrity')
    offset=0
    def mask(h,w):
        nonlocal offset
        size=(h*w+7)//8
        result=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
        offset+=size
        return result
    for cohort,kind,pair,count,production,endpoint,reason in META:
        colours=[mask(12,155) for _ in range(count)]
        digits=[mask(14,100) for _ in range(2)]
        yield cohort,kind,pair,production,endpoint,reason,colours,digits
    if offset!=len(raw):raise ValueError('Trailing mask bytes')

class Bundle1457VitalsTests(unittest.TestCase):
    def test_exact_digit_and_endpoint_replay_with_production_precedence(self):
        counts=Counter()
        for cohort,kind,pair,production,endpoint,reason,colours,digits in cases():
            with self.subTest(cohort=cohort,kind=kind,pair=pair):
                self.assertFalse(any(np.any(a&~b) for a,b in zip(colours,colours[1:])))
                self.assertFalse(np.any(digits[1]&~digits[0]))
                self.assertEqual([decode(m,t) for m,t in zip(digits,(140,175))],[pair,pair])
                self.assertEqual(_fill_from_mask(colours[0]),production)
                self.assertEqual(paired_endpoint_fraction(*colours[:2]),(endpoint,reason))
                if cohort=='control':
                    self.assertTrue(compatible_pair(pair,production))
                    counts['production_control']+=1
                    if endpoint is None:counts['endpoint_abstains_on_control']+=1
                elif pair is None:
                    self.assertIsNone(production);self.assertIsNone(endpoint)
                    counts['unknown']+=1
                elif endpoint is None:counts['weak_anchor']+=1
                else:
                    self.assertTrue(compatible_pair(pair,endpoint))
                    counts['recovered']+=1
        self.assertEqual(dict(counts),dict(production_control=3,endpoint_abstains_on_control=1,unknown=2,weak_anchor=2,recovered=1))

    def test_dark_background_not_a_general_fill_estimator(self):
        outcomes=Counter()
        for cohort,kind,pair,production,endpoint,reason,colours,digits in cases():
            for result in dark_geometry_comparison(colours[3:],pair):
                outcomes[result['status']]+=1
                if result['status']=='incompatible':self.assertTrue(result['near_full_incompatible'])
        self.assertEqual(dict(outcomes),dict(incompatible=6,numeric_unavailable=4,compatible=4))
