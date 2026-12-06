"""Final 0.63.47 evidence, 14:41 UTC: visually audited 559 XP / 25 SP.

Eleven observations, ten distinct original threshold-mask pairs.
Retained as a cross-bundle regression, not training data for 0.63.48.
No background pixels, player identifiers or OCR-dependent labels.
"""
import base64,zlib,hashlib
import numpy as np
BASE='eJztlLFKA0EQhv+9W3ELk+ytjYjg5HK+QR5gkix46eIb+Aixs7BYReEOBU1qCx/B0tIi4GsEIthaWnrh5AoXTQJWkr/aYb9ZmIFvgf8aBQRfRwc6+zimISA398WbhwYEURWaOIto3pyKwENBE358bWH6MjrYOdXU3YjC6wYSnGsPHRiyCqxkOg5kfa8ZZi5ht+0481B9pWM5JnmR9KO4KN0lTMIaW+zP1c0i03k3HZPcjkCHPHN9Q1rhyUNl06oRXES5scppwhFsriEx8FcgYpneQDmbk2RNZF1sswJV9B0VYS1ocT3s7bbvTh6G02dwLW437sXEX0HV8+ONH7c8yis8u87ieM6gdAaLnVG/OIPVncGyzmDujF7GGVE50yudwZ86U3wNpTNYO+PnE7fRXns='
RECORDS=(
(1, '00e752f94ec8e207a5a4880978ab1838e0fd33a92d53ca0b5c41b9c9cf03bf41', ()),
(3, '00e752f94ec8e207a5a4880978ab1838e0fd33a92d53ca0b5c41b9c9cf03bf41', ()),
(6, '4c0e0c38868236b23f826bf65a384bf1871c67c11077dbdd8212bb3019a509e7', ((352,1),(360,64),(482,16),(528,16),(1354,16))),
(7, 'e8ca1bfb04943d6d2dd7484d0470e52213b69b580e6bab365731482f8b465c71', ((356,4),)),
(9, 'ced4bc34bf8bc3a319c401f874b6d51d84e1bdf5bf62fc09abfe1edecc5ca113', ((356,4),(416,8))),
(10, '6d409e29be32f5d75f350e49d1bded8d50bf7ea1d56a922b16908135703a5fd6', ((356,4),(1389,2))),
(12, '67b6f62fb1033210e5bd408068932b40435aa8c92800bffff39db8cb5ad81c42', ((352,1),(368,8),(409,128),(416,8),(482,16),(528,16),(1055,32))),
(13, 'f7487eafb2f4b62c20c086de7834de8033224df0f1ae18b7ff67f0ff04e2dc6c', ((242,1),(277,128),(356,4),(397,32),(1130,32),(1137,64),(1169,16),(1185,128),(1389,2),(1395,16))),
(14, '1023f7e1ba8a317db53ecc00d04016af376f53e9ae4fa7e67c53e7d6dd9ebe7c', ((242,1),(277,128),(356,4),(1130,32),(1169,16),(1185,128),(1389,2),(1395,16))),
(15, '4fe0b8a6f8dc8272cd804bd0045c33cb2acff0bc5eca975729cfc6b20e5b999d', ((242,1),(277,128),(356,4),(1130,32),(1169,16),(1279,128),(1389,2),(1395,16))),
(16, '2c9650e13851c1b5c9c7b9636fc515c262c4a964b165facad89c941135f3609a', ((235,32),(242,1),(277,128),(305,32),(356,4),(397,32),(402,1),(439,64),(449,4),(534,16),(535,32),(1130,32),(1133,4),(1137,64),(1169,16),(1184,2),(1185,128),(1271,64),(1341,1),(1389,2),(1395,16))),
)
PARTIALS=(1,3,6,7,9,10,12)
NATIVE=(13,14,15,16)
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
