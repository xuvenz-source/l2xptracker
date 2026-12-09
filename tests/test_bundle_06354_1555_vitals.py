"""Exact selected 0.63.54 vital masks, final bundle 15:55 UTC.
Recorded native pairs are claims, not independent visual ground truth.
"""
import base64,hashlib,zlib,unittest
import numpy as np
from vital_digits import decode
from vitals import _fill_from_mask,paired_endpoint_fraction,compatible_pair
from replay_vital_evidence import profile_geometry_audit

META=[
('missing','hp',0,(188,663),None,'weak_anchor',None),
('missing','hp',1,(188,663),None,'weak_anchor',None),
('missing','hp',2,(165,663),None,'weak_anchor',None),
('missing','hp',3,(177,663),None,'weak_anchor',None),
('missing','mp',0,(2,252),None,'weak_anchor',None),
('missing','mp',3,(42,252),26,'candidate',None),
('control','hp',0,(111,663),26,'candidate',26),
('control','mp',0,(29,252),18,'candidate',18)]
DATA='eNrtmDFu2zAUhkmaSIwgYMjNWSymJ3A3Fyhqeuo10p6g6JShqJWtQ9AgN+g9ujhLpwK9AoNeQJ7iQQhLx5JJ8zGJIstJgIrw4JCi8v/C+/g/GaF2NDJwjhJj0rW5UdoxJlub2s3QxNw8eLdubR0kMmdQaoxem0queGLytalOfjwKHUygg/OFA2PmA9476fWs5/CCcEy1llIu/z0VglAqlgtjwWWa8uXC3h5hbKdYuNJ2jZc77AevdowvLpYLrN/fZ4zVfU5Ka1RRVfFIxx+O71YlxGoH2kBVO1ri1h3glriWuJdEXFB6C+ICum6Jmz4Dcet0LYlLIXGBgwl0UBI37K2I0/cTJzNHHOWuttUpcrXN+h5xnHu1jb3avvCIY2wj4qRH3P2qyEOqfOKsopa4pyMuh8QFZX1LXPYcGRchTkPickhc4KAk7u2Xk2rEXc6yeMapwcDVNiGOOCWlq207VrWtlHLEUboJceNZFs84hVCgilRQtSKO0pa4dvzvgxF2UEKA+ZHAvPyDYI7Lq6Q80rL4bsHBtFxIVcrLU4dTLla7s8vsKtuCXI/ZRuXircgNRzJFMpjanVMaiYE03Kk5D6Y6OdkJd07S92GXeJChk/CyG3FQ00FnlvbA3RAOp0YvxehhXaO7s2+hURw1Khs1yioZ7c5DaebNebOlKrXUWdEv7AgieJG66AeXAhXK92zs9ovUxdLGK1fFY+nSLi57oyM0xuVukuwnLGmeLNsgaL0NuegRckdnKlKUXVBGosky+ssHoIw+vgNldAbLaPYb8DL6Xs3B64iDV/UdfAIOPld0MAeX/bmEDiIoRxz8gg5yBh2cToGD659heHRurr9WcWBux3w4HFZ8K55Ovbdi6nXDSrlu2C64Hn3R9D7Yo2/4VqwUqqiKVFD1FD16An9NsfUaeyND8OBG8OBG8OBWCKKEYBTXdWCjGN4tcii9FKOHdY3aKEYwiiNG5TMYBT8A2ChuuFS1F8XCzzbhZRsRLtuQyly2dYnLNoyUy7ZkfztRrL0orihX3yXXi+KEPiaK/wEdSaFF'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=7557 or hashlib.sha256(raw).hexdigest()!='1ba35948c2735ce135d96ebd5f5792ff5863aa7deeb105a15ad82bae6092ae5a':
        raise ValueError('06354 mask integrity')
    offset=0
    def mask(h,w):
        nonlocal offset
        size=(h*w+7)//8
        result=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
        offset+=size
        return result
    for cohort,kind,index,pair,end,reason,production in META:
        h=10 if kind=='hp' else 12
        colours=[mask(h,155) for _ in range(3)]
        digits=[mask(h+2,100) for _ in range(2)]
        yield cohort,kind,index,pair,end,reason,production,colours,digits
    if offset!=len(raw):raise ValueError('Trailing mask bytes')

class Bundle06354VitalTests(unittest.TestCase):
    def test_preserve_numeric_and_fill_claims(self):
        for cohort,kind,index,pair,end,reason,production,colours,digits in cases():
            with self.subTest(cohort=cohort,kind=kind,index=index):
                self.assertFalse(any(np.any(a&~b) for a,b in zip(colours,colours[1:])))
                self.assertFalse(np.any(digits[1]&~digits[0]))
                self.assertEqual([decode(m,t) for m,t in zip(digits,(140,175))],[pair,pair])
                self.assertEqual(_fill_from_mask(colours[0]),None if production is None else production/155)
                self.assertEqual(paired_endpoint_fraction(*colours[:2]),(None if end is None else end/155,reason))
                if cohort=='control':self.assertTrue(compatible_pair(pair,production/155))
    def test_missing_hp_moderate_measurement_is_not_a_verified_endpoint(self):
        for cohort,kind,index,pair,end,reason,production,colours,digits in cases():
            if cohort!='missing' or kind!='hp':continue
            audit=profile_geometry_audit(colours,pair)
            self.assertTrue(audit['band_observation']['production_empty'])
            self.assertTrue(audit['profiles'][1]['compatible'])
            self.assertEqual(reason,'weak_anchor')
            self.assertIsNone(end)
