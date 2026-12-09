"""Selected captured fill and digit masks, not independent numeric truth."""
import base64,hashlib,zlib,unittest
import numpy as np
from vital_digits import decode
from vitals import _fill_from_mask,paired_endpoint_fraction,compatible_pair
from replay_vital_evidence import endpoint_segment_audit

META=[
('native','hp',1,10,155,12,100,(531,663),(145,145,145),None,'detached_tail'),
('native','hp',7,10,155,12,100,(612,663),(116,116,117),116,'candidate'),
('native','mp',0,12,155,14,100,(168,252),(97,97,97),None,'endpoint_disagreement'),
('missing','hp',0,10,155,12,100,(177,663),(None,41,41),None,'weak_anchor'),
('missing','mp',0,12,155,14,100,(44,252),(None,None,None),27,'candidate'),
('control','hp',3,10,155,12,100,(529,663),(124,124,124),124,'candidate'),
('control','mp',3,12,155,14,100,(158,252),(97,97,97),97,'candidate')]
DATA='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'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=6675 or hashlib.sha256(raw).hexdigest()!='40fce7eb3b6d36e14802cd6c545553d6245192afe476a1c8f29014d959fcc449':
        raise ValueError('1716 vital mask integrity')
    offset=0
    def read(h,w):
        nonlocal offset
        size=(h*w+7)//8
        mask=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
        offset+=size
        return mask
    for category,kind,index,h,w,dh,dw,pair,ends,endpoint,reason in META:
        yield category,kind,index,pair,ends,endpoint,reason,[read(h,w) for _ in range(3)],[read(dh,dw) for _ in range(2)]
    if offset!=len(raw):raise ValueError('Trailing mask bytes')

class Bundle1716VitalTests(unittest.TestCase):
    def test_recorded_masks_preserve_all_estimator_outcomes(self):
        for category,kind,index,pair,ends,endpoint,reason,fill,digits in cases():
            with self.subTest(category=category,kind=kind,index=index):
                self.assertFalse(any(np.any(a&~b) for a,b in zip(fill,fill[1:])))
                self.assertFalse(np.any(digits[1]&~digits[0]))
                self.assertEqual([decode(m,t) for m,t in zip(digits,(140,175))],[pair,pair])
                self.assertEqual([_fill_from_mask(m) for m in fill],
                                 [None if e is None else e/155 for e in ends])
                self.assertEqual(paired_endpoint_fraction(*fill[:2]),(None if endpoint is None else endpoint/155,reason))
                if category=='control':self.assertTrue(compatible_pair(pair,ends[0]/155))

    def test_detached_tail_is_not_fixed_by_trimming_to_first_segment(self):
        _,_,_,pair,_,_,_,fill,_=next(cases())
        audit=endpoint_segment_audit(fill,pair)
        for row in audit:
            self.assertEqual(row['status'],'detached_tail')
            self.assertEqual(len(row['segments']),2)
            self.assertEqual(row['segments'][0]['stop'],116)
            self.assertEqual(row['segments'][1]['stop'],145)
            self.assertFalse(row['first_segment_compatible'])
        self.assertEqual([a['segments'][1]['start'] for a in audit],[133,131])

    def test_segment_diagnostics_do_not_turn_disagreement_into_a_candidate(self):
        for category,kind,index,pair,_,endpoint,reason,fill,_ in cases():
            audit=endpoint_segment_audit(fill,pair)
            if reason=='weak_anchor':self.assertEqual(audit[0]['status'],'weak_anchor')
            elif reason=='endpoint_disagreement':
                self.assertEqual([a['segments'][0]['stop'] for a in audit],[101,97])
                self.assertEqual(paired_endpoint_fraction(*fill[:2]),(None,reason))
            elif category=='control':
                self.assertTrue(all(a['first_segment_compatible'] for a in audit))
            elif category=='native' and kind=='hp' and index==7:
                self.assertFalse(any(a['first_segment_compatible'] for a in audit))

    def test_row_endpoint_distribution_exposes_detached_tails_and_weak_dark_bands(self):
        from replay_vital_evidence import row_endpoint_audit
        for category,kind,index,pair,ends,endpoint,reason,fill,_ in cases():
            audit=row_endpoint_audit(fill)
            for mask,profile in zip(fill,audit):
                self.assertEqual(profile['anchor_rows'],int(np.count_nonzero(mask[:,:8].sum(1)>=4)))
                self.assertEqual(sum(v['rows'] for v in profile['first_segment_histogram']),profile['anchor_rows'])
                for row in profile['rows']:
                    self.assertLessEqual(row['first_segment_stop'],row['last_stop'])
                    self.assertEqual(row['detached'],row['first_segment_stop']!=row['last_stop'])
            if category=='native' and kind=='hp' and index==1:
                self.assertEqual(audit[1]['first_segment_histogram'],
                                 [dict(stop=9,rows=1),dict(stop=14,rows=1),dict(stop=116,rows=8)])
                self.assertTrue(any(row['detached'] for profile in audit for row in profile['rows']))
            if category=='missing' and kind=='hp':
                self.assertEqual(audit[0]['anchor_rows'],0)
                self.assertEqual(audit[1]['first_segment_histogram'],[dict(stop=9,rows=3)])
                self.assertEqual(audit[2]['first_segment_histogram'],[dict(stop=9,rows=2),dict(stop=41,rows=3)])
            if category=='missing' and kind=='mp':
                self.assertEqual(audit[0]['first_segment_histogram'],[dict(stop=9,rows=2),dict(stop=27,rows=6)])

    def test_row_audit_keeps_small_gaps_but_exposes_far_tail_and_unanchored_ink(self):
        from replay_vital_evidence import row_endpoint_audit
        mask=np.zeros((10,100),bool)
        mask[1,:8]=True
        mask[1,12:25]=True
        mask[1,80:85]=True
        mask[2,70:90]=True
        audit=row_endpoint_audit([mask,mask,mask])
        for profile in audit:
            self.assertEqual(profile['rows'],[dict(row=1,first_segment_stop=25,last_stop=85,detached=True)])
            self.assertEqual(profile['first_segment_histogram'],[dict(stop=25,rows=1)])
        self.assertTrue(all(p['rows']==[] for p in row_endpoint_audit([np.zeros_like(mask)]*3)))
