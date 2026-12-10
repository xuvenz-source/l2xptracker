"""04:21 UTC follow-up: original foreground only, no background/session data."""
import base64,zlib,unittest
import numpy as np
from glyph_core import unpack_mask
from xp_exact17 import recognise_fallback
from verified_rewards_06330 import recognise
from observed_numeric_pairs import decode_field
from target_pairs_06357 import analyze

ROWS={
2:(17,4,16,23,229,'eJx1kE1KA0EUhKt/wJds8noQDDJIp+0DJJCF7p6hF5OdOYI30L2LGX9gAlGcwRt4Aa8g5gAeIUfwCBlFEQJ+26L4qCoBj28I2tzllAMKI5y+MVDiB3LjOghg1UpbGKffn1bm9ig9X2zSzC/45PWzz+T6OlEVSaGXiZSVVWvJvBTiE99zsC3sTZxz6DSaUTR6hImf7UvdDsqWmnhdO67zy15IgzUOFC10FG+LkBrtvzRIS+6K57bTNEM4LDOhSpGOKotCgjMef4QpNtPJy3zv0DwOwaZ4wHF5ZX+X/G3aRf8XdM/ssAXRjyxe','eJx1kE1KA0EUhKt/0JcsktdDFkFm0WnnAAlkobtn6MVkZ27gEeLeRUdHmECETPAGXsAjKHoAj+BRMooiBPy2RfFRlQCPbwjaVDlyQGGE81cGEn4gN66DAFZttIVx+m27MXe9+Hj1GWd+wWfPyy6T6yLSCqTQyUSSsqgk81KKj3zPwe5gb4s5B1XlmlE2eoQJZgOpt/20o6a4qR3Xg2UnxP47jhUtdCHeliE22n9pENfcFi9tq2mGcFhnQitFulBZISS44PFHmOJlOnmaH52Y3hBsygecpmv7u+Rv0yH6v6B95oA9GaIp/w=='),
5:(17,4,13,24,153,'eJxrYWCQYWBiZGBhqGD4wMDE4MTAoMDAyNDAxKDI0ABkKMoYCPC49EUYnxBgaAhubxOYwMLBqOShxNLCoeCgoODQ4aHA2BGoIqjowCKgPEFIxUV5PoOIxsQTExYwcU/w8BR+JKDBwCXiIeIRwMjAoeLSycggwNAopMKl4OHQwiSk5MJoUPDAwuCSpcBhhQqGj7xSMg0A0rke+g==','eJxrYWCQYWBiZGBhqGAoYGBicGJgUGBgZGhgYlBkaAAyFGUMBHhc+iKMTwgwNAQ3twlMYOFgUPJQYmjhUHBQUHDo8FBg7AhUEVR0YBFQniCkwqIsz8CiMbFjwgIm7gkensKPBDQYuEQ8RDwCGBk4VFw6GRgEGBiEVLgUOBxamISUXBgNEg5YGFwyFDisUMGQyCsl0QAALbMb0w=='),
1:(17,4,16,23,234,'eJxrY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x2PBEneHh0YiCD0rufXItXCkFHBueVCZZiKR1CDJ5TjBi6ZhpxOI5Wc2T0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwbhZQlmFk8OpsU3GYauSQ4ejYICmgKqXQKVHxQskl8YJMpKGfDP/Fxew+H5Tx2pUo5l16YT2GAEUo7MGAAqFIJTBkeCMUHxAC+vT1U','eJxrYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFZ84bHiizvDwaETBByV3PrkWLpUCjg1PKpMsRFI6BJk8JxixdExUYuGcrOLJ6DKTUVBhopJDI0cgk4KnEovDRCEVh4+KTp0KLEkKSipCKh4CilwKLifVD/ycpFTTIbBEI1CFv6eGxaXIpdOIRdGFY6JEg4CSi4cgk0grlzKjYAdDR6PHRBWHNo9GIWUJJhaPTiYFt5lGLgmMngyCAppCKp0CBReUTBIf2GQKytnwTzzc1sOhKceuVCnn0gvzKQwwQmkHBgyArhQD8AExAIubOIM='),
}
TARGETS={
2246:('eJxjYKApKGQzYAFSBQyMKiAui4dhgwKQcmBgVADxHR1DCh+pJzh0PPeUAXKZuLgWeExUaWLxWOQhAOQLBHjKuXSqCC+qFXJvAPKbmjyFVDwVWoU4JrmAlKsIeExU8mTSmOAyCWQcn0KTTccnD36bKpV+yp0OAN2KGXY=','eJxjYKApKGQxYAFSBQyMKiAui4dhgwKQYmBgVADxHR1ZCpNUFRw6nnrKALlMXFwLPCaqNLF4LPIQAPIFAjz5XDpVhBfVCjk3APlNTZ5CKp4KrUIck1xAylUEPCYqeTJpTHCZBDKOT6HJpOOSB59JkUov5U4HAPUOF9E='),
2254:('eJxjYKApKGQzYAFSFQyMKiAui4dhgwKQcmBgVADxHR1DCh+pJzh0PPeUAXKZuLgWeExUaWLxWOQhAOQLBHjKuXSqCC+qFXJvAPKbmjyFVDwVWoU4JrmAlKsIeExU8mTSmOAyCWQcn0KTTccnDz6bKpV+yp0OAOLjGX0=','eJxjYKApKGQxYAFSBQyMKiAui4dhgwKQYmBgVADxHR1ZCpPUFRw6nnrKALlMXFwLPCaqNLF4LPIQAPIFAjz5XDpVhBfVCjk3APlNTZ5CKp4KrUIck1xAylUEPCYqeTJpTHCZBDKOT6HJpOOSB59JkUov5U4HAPY8F9M='),
2262:('eJxjYKAt6GBQSTIE0owSYC5LAyML5wQggxMirWFRWeDTV7zILwbMZWxQ8WRi6VIy6nIA87n4lTxEll/8yhIEUR7RKeSgotChrDQBzGVy8ZjEbMjiOFOkAcwXlLKZINC+8MlxFSq4HAAhIxX0','eJxjYKAt6GBQSQLRjBJgLksDIwtjA5DBCZHWsKg0cOkLXuDnA+YyNqh4MrF0KRk0OYD5XOxKHgzsF7+wBEGUO3QKOagodCgqTQBzmVw8JjEZsjjMZGkA8wWlTCYItCseYVehgssB1pkS1g=='),
}

def packed(value,h,w):
    return unpack_mask(zlib.decompress(base64.b64decode(value)),h,w)

def row(i,thresholds):
    h,y,e,x,b,*data=ROWS[i];masks={}
    for t,value in zip(thresholds,data):
        m=np.zeros((h,345),bool);m[y:e,x:b]=packed(value,e-y,b-x);masks[t]=m
    return np.zeros((h,345,3),np.uint8),masks

class FollowupEvidenceTests(unittest.TestCase):
    def test_818_exact_context_recovers_both_fields(self):
        rgb,masks=row(2,(235,245))
        self.assertEqual(recognise_fallback(rgb,_mask_for=masks.__getitem__),((818,41),'exact_padded'))
        masks[245][4,50]=not masks[245][4,50]
        self.assertEqual(recognise_fallback(rgb,_mask_for=masks.__getitem__),(None,None))

    def test_complete_witness_and_mutation(self):
        for i,kind,ts,expected in ((5,'shot',(230,250),'Use Soulshot: D Grade.'),
                                 (1,'adena',(180,195),'You have earned Bloody Axe Insignia.')):
            rgb,masks=row(i,ts)
            self.assertEqual(recognise(rgb,kind,_mask_for=masks.__getitem__),expected)
            masks[ts[1]][8,100]=not masks[ts[1]][8,100]
            self.assertIsNone(recognise(rgb,kind,_mask_for=masks.__getitem__))

    def test_followup_target_preserves_unseen_controls(self):
        for i,values in TARGETS.items():
            masks=tuple(packed(v,18,125) for v in values)
            self.assertIsNone(analyze(masks,'geometry_verified',reviewed=True)['candidate'])
            expected='Ol Mahum Guerilla' if i==2246 else None
            self.assertEqual(analyze(masks,'geometry_verified',followup=True)['candidate'],expected)

    def test_new_numeric_pairs_are_separate(self):
        for label,w,a,b in (('7',6,'fc108210c21840','fc108210421840'),
                            ('3',5,'f042618423f0','f042618423f0'),
                            ('2',5,'7042111998f8','7042111998f8')):
            masks=[unpack_mask(bytes.fromhex(v),9,w) for v in (a,b)]
            self.assertIsNone(decode_field(*masks,'adena',reviewed=True)[0])
            self.assertEqual(decode_field(*masks,'adena',followup=True),(int(label),'verified'))
        masks=[unpack_mask(bytes.fromhex(v),9,6) for v in ('39083e8e187278','39083e8e185270')]
        self.assertIsNone(decode_field(*masks,'adena',followup=True)[0])

if __name__=='__main__':unittest.main()
