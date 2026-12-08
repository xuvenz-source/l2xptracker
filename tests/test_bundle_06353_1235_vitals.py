"""Exact selected 0.63.53 masks from 20261208T123538504211Z.

Native claims are not independent visual ground truth. No RGB, usernames,
timestamps or complete screenshots retained.
"""
import base64,hashlib,json,zlib,unittest
import numpy as np
from vital_digits import decode
from vitals import _fill_from_mask,paired_endpoint_fraction,compatible_pair

META=json.loads("[[\"history\",\"hp\",0,10,155,12,100,[288,622],[65,72,72],72,\"candidate\"],[\"history\",\"mp\",0,12,155,14,100,[24,239],[9,9,9],14,\"candidate\"],[\"history\",\"mp\",6,12,155,14,100,[26,239],[9,9,9],14,\"candidate\"],[\"missing_fill_history\",\"hp\",0,10,155,12,100,[138,622],[null,34,34],null,\"weak_anchor\"],[\"missing_fill_history\",\"hp\",1,10,155,12,100,[145,622],[null,36,null],null,\"weak_anchor\"],[\"missing_fill_history\",\"mp\",0,12,155,14,100,[42,239],[null,null,null],27,\"candidate\"],[\"success_controls\",\"hp\",0,10,155,12,100,[116,622],[29,29,29],29,\"candidate\"],[\"success_controls\",\"hp\",4,10,155,12,100,[663,663],[154,154,154],154,\"candidate\"],[\"success_controls\",\"mp\",0,12,155,14,100,[47,239],[30,30,30],30,\"candidate\"],[\"success_controls\",\"mp\",4,12,155,14,100,[252,252],[154,154,154],154,\"candidate\"]]")
DATA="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"
def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=9655 or hashlib.sha256(raw).hexdigest()!='7c9b4af092a4661fa81dcd8a35a75aeb133d1243d563fc6d59ad23dab5d1c20d':
        raise ValueError('06353 mask integrity')
    offset=0
    def mask(h,w):
        nonlocal offset
        size=(h*w+7)//8
        out=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
        offset+=size
        return out
    for cohort,kind,index,h,w,dh,dw,pair,ends,endpoint,reason in META:
        colours=[mask(h,w) for _ in range(3)]
        digits=[mask(dh,dw) for _ in range(2)]
        yield cohort,kind,index,tuple(pair),ends,endpoint,reason,colours,digits
    if offset!=len(raw):raise ValueError('Trailing mask bytes')

class Bundle06353VitalsTests(unittest.TestCase):
    def test_exact_native_claims_and_fixed_fill_profiles(self):
        for cohort,kind,index,pair,ends,endpoint,reason,colours,digits in cases():
            with self.subTest(cohort=cohort,kind=kind,index=index):
                self.assertFalse(any(np.any(a&~b) for a,b in zip(colours,colours[1:])))
                self.assertFalse(np.any(digits[1]&~digits[0]))
                self.assertEqual([decode(m,t) for m,t in zip(digits,(140,175))],[pair,pair])
                w=colours[0].shape[1]
                self.assertEqual([_fill_from_mask(m) for m in colours],[None if e is None else e/w for e in ends])
                self.assertEqual(paired_endpoint_fraction(*colours[:2]),(None if endpoint is None else endpoint/w,reason))
                if cohort=='success_controls':self.assertTrue(compatible_pair(pair,_fill_from_mask(colours[0])))
                elif cohort=='history':self.assertFalse(compatible_pair(pair,_fill_from_mask(colours[0])))
                else:self.assertIsNone(_fill_from_mask(colours[0]))

    def test_weaker_paired_thresholds_do_not_recover_missing_hp_anchor(self):
        for cohort,kind,index,pair,ends,endpoint,reason,colours,digits in cases():
            if cohort=='missing_fill_history' and kind=='hp':
                self.assertEqual(paired_endpoint_fraction(*colours[1:]),(None,'weak_anchor'))
            if cohort=='history' and kind=='hp':
                self.assertEqual(paired_endpoint_fraction(*colours[1:]),(None,'detached_tail'))

    def test_audit_explains_new_weak_anchor_and_detached_tail_cases(self):
        from replay_vital_evidence import profile_geometry_audit
        for cohort,kind,index,pair,ends,endpoint,reason,colours,digits in cases():
            audit=profile_geometry_audit(colours,pair)
            if cohort=='missing_fill_history' and kind=='hp':
                self.assertLess(audit['profiles'][0]['anchor_rows'],audit['profiles'][0]['required_anchor_rows'])
                self.assertEqual(audit['weaker_pair']['reason'],'weak_anchor')
            elif cohort=='history' and kind=='hp':
                self.assertEqual(audit['weaker_pair']['reason'],'detached_tail')
                self.assertTrue(audit['profiles'][1]['compatible'])

    def test_missing_hp_has_empty_strong_mask_and_relaxed_tail_noise(self):
        from replay_vital_evidence import profile_geometry_audit
        count=0
        for cohort,kind,index,pair,ends,endpoint,reason,colours,digits in cases():
            if cohort!='missing_fill_history' or kind!='hp':continue
            band=profile_geometry_audit(colours,pair)['band_observation']
            self.assertTrue(band['production_empty'])
            self.assertEqual(band['moderate_nonempty_rows'],3)
            self.assertTrue(band['moderate_rows_contiguous'])
            self.assertEqual(band['moderate_last_column_exclusive'],ends[1])
            self.assertGreater(band['moderate_max_gap'],colours[0].shape[0])
            self.assertGreater(band['relaxed_pixels_after_moderate_end'],0)
            self.assertGreater(band['relaxed_pixels_after_end_in_moderate_rows'],0)
            count+=1
        self.assertEqual(count,2)
