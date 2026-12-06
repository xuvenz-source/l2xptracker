"""0.63.47 13:28 UTC diagnostic bundle: ten audited 299 XP / 13 SP rows.

Only original threshold masks, no RGB backgrounds or player identities.
Six partials and four native successes; rows 9/10 have identical masks.
XOR byte deltas preserve exact original geometry and are digest checked.
"""
import base64,zlib,hashlib
import numpy as np
BASE='eJztkz1OAzEQRj97jXCxCV5XiMrZLD1FCspJcJF0yw3CDaCjoHD4kbwCiSQnAFHQUlKmiMQ1kECi5QgsCFJgoiwVEvBV9vjZI4/0gN8aCfD3pYPZ3OibXUDwOp4ClBuw2UZx6xNTFiMMeIACU7p5bOL+brS+us8anaUkOl0pOwxUQObaWAmS6I65wPAy8i4jRxPyAapOVCrGRhxmvSSFz90xdEYGMYX/6vhEt591W2fnIxxd04PraaMkbgNUNKwcwSWm0Fa6srANWygpkIcjYKnonkE6WxhBUMa61HpRtjOfURbVeJPq0dZaa7h3cdCfgGppazlm03AEsztzT8K46ih949n/LE7gDKo6I+QiZ6JqzvAvnXFzncGrM6qKM+zDGXb1Q87Eb87s/EVnXgCP+18k'
RECORDS=(
(1,'8623a293d98cdc2618d3941abce4d13f6ce75c8b8e9d7b2c6ec07c7f1c528cfc',()),
(2,'780dea92d5b0326c40e2967c7c1445158e13349e2f4e5af3106ed424c73b7ec2',((242,1),(305,32),(1130,32),(1169,16),(1389,2),(1395,16))),
(3,'40d81f69fda6e08925d62b64bb4b35b161b4866e620c155f835d02bf724914f4',((242,1),(277,128),(305,32),(1130,32),(1169,16),(1389,2),(1395,16))),
(4,'e4d75c0358ad6fd43059b9e011eaba3e621db1c7aa5c9c7b3662487fabc576f1',((242,1),(283,4),(305,32),(356,4),(416,8),(543,4),(586,16),(1130,32),(1169,16),(1191,64),(1389,2),(1395,16))),
(7,'8a2051ef5593959425a48ef07f526db8d3e28b2cfc318ee0a449ac8993d4e998',((305,32),(1169,16),(1185,128),(1395,16))),
(8,'81931046d975c9af20d7b165eb73b9abef41567e4f4435bad5315244ad7c681b',((276,64),(283,4),(305,32),(1130,32),(1169,16),(1279,128),(1389,2),(1395,16))),
(9,'583d531c3d6e1ef146d019fa772b55cd55a93e95a0a97b443e2ce5e3068a49b1',((276,64),(277,128),(305,32),(1185,128),(1279,128))),
(10,'583d531c3d6e1ef146d019fa772b55cd55a93e95a0a97b443e2ce5e3068a49b1',((276,64),(277,128),(305,32),(1185,128),(1279,128))),
(11,'1bf41b8749b40544eeb9378139a1bd916385da2e64a4a6ec2072dbd1dec41431',((276,64),(277,128),(402,1),(448,128),(1137,64),(1185,128),(1279,128))),
(12,'1b1dec05c838af44aebd9866031045e787be7d6033d9ab6e071e6e7276562839',((276,64),(277,128),(1185,128),(1341,1),(1389,2))),
)
PARTIALS=(1,2,3,4,7,8)
NATIVE=(9,10,11,12)

def xp_cases():
    h,w=19,345
    n=(h*w+7)//8
    base=zlib.decompress(base64.b64decode(BASE,validate=True))
    if len(base)!=2*n:raise ValueError('mask length')
    for source,digest,changes in RECORDS:
        raw=bytearray(base)
        for pos,bits in changes:raw[pos]^=bits
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('mask digest mismatch: '+str(source))
        lo,hi=(np.unpackbits(np.frombuffer(raw[i:i+n],np.uint8),count=h*w).reshape(h,w).astype(bool) for i in (0,n))
        if np.any(hi & ~lo):raise ValueError('threshold nesting')
        row=np.zeros((h,w,3),np.uint8)
        row[lo]=(235,0,235);row[hi]=(255,0,255)
        yield source,row,digest
