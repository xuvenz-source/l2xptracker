"""Final 0.63.47 diagnostic vital masks (14:41 UTC), comparison only.

Thirteen recorded native fill conflicts and four missing-fill observations.
Some HP pairs overlap the prior 13:28 export. No raw RGB or name pixels.
"""
import base64,zlib,hashlib
import numpy as np
ENCODED='eNrtmsFu2zYYgElZcJTAkMlL4QCeo76Be/MAo1GQYHsNtTnsmmMOBSzVRbxD4eYRtifYK0hwUN/aRxg1H3q1sUMzzLNGSZRIiq7jxUnXAw0YkH9F1hfx//hb+gnAhldIQofE82zbxKaBMc53nCDXwaib7zgwjfqBwXYQ18XEKY4wITbLI04wcrNtu2M37I4J7vlyiQs2UIGSyiipPErl3UFFjwD2wSaqYwsm9DV6LYR8MKChiS+EQnBMQ3HIQ0cEHdHQLeGh5txq0tDygof2bs09Glr1eKi2fJmGkjYPwdWz9LuSsQCWgOyvhiLr29M0FEdCbNDK+KcC/4DxByK/k/IvviZ/q5mBiVdxnPH/GYv87SCNfbxS+YV/8/j9Gn78Jf7LNfxI5G8q/N+v4X9X5R+8+ykN/Z1EE9+fpZvJ5qzWrmnXtGu7uhZu5RpxSOkaNg95VqPAKl0zbPSau4at0jULozdFVkN4fV1m9ZFd38U14niAU+1XqUBJZUhU3joqJFFt59pwNoyHryXX/Nif+77kWuiFPdeVcpV0vTajKMb6FuG3fSSN9dKy3n9nSbm6aoBa40zK1ZUB4NiQXYNBMApk18KYTErfmGvD2aTkHxT84dwPJNfCC4V/3n3RvpD5l+hZlX9F+Y+q/OZ5p8Jfrwn8uWswiEaBL7kWxotZHMuuTT9PFtMriT+i/FEkuUb5L0NXcm3ejav8q9az8fOWzN9K+ZHo2qp9dt65kV2T+TPXhsNoWvAz1+J//vq0SLZybS64hjDPagwRd62DeV1z0Zy7Bg1TyGpXyOrGTq4RAjZQgZLK4FSEuyZTAYFqy7o2hKprvuqa615WXXO8vuIaaquu2YprP+wprtVGimtwpLo2U10bDhXXUv6Kayr/3CF9xbVuW3XNVlyb7qmujRTX4FR17bPq2nCquOarrlH+qmvOH1X+Fep2FNcatuLatKm6NlVd+6i4liTUtYl2TbumXfsqrm1X1+jlJYRlNaJZfVhkNXAwtlhWd6hrKD+H2+26OLZYVkOa1fkOSDdoVl+zrE7v1+o7uUY8gWp/PZVRUiHk4hd3U1HX7k3Fbw4E10DVtVeO6lpvk2tGnqtnP3LXYO6aUVNdg9y1N3muRtGkSEJwzFyD8N5zxStlruj2N7rG+G+mnQp//Q7+K+ZaPBPmimDXuWKpzhXPq/wtS3DNyF2j/DcSfyLz567VaqlrdCs4Hnw4T0Mkjj/FcbiFa7Zh2DQD83Mg9ynG1+yDZRT5CoBHx+BXdnFpxYCdYgetGEXqA3xolk5QU+h9hHffZLYNYNt1gQqto6K3mo5I9WQtFZaoAPnFewjXlBBRQs25Etq7VUK1pRKCK/WUa4bx+M2aWEsN+Wro2+C/UmMDlX/wf/P7OX89lWkOrAv6zZlYgw+1dBJYNhp9q9HUrmnXtGv34ze2de3W0q5p17Rrj13XEl3XtGvatQfn3+BaT7umXdOuPcBvyLtd03VNu6Zde+S6pp+NaNe0a4/u2m+//+e6Rgjh/TV8KPTXsMU7WQfpGi2WySexxftr2WqoopOVrYZinaxOfbf+msf7a3hf6K9VqMr+2skLi/fXvkh1UH/g/lrPBa6TjzXrTzltx3FQPtblGq0ewj/nYy2s0bJu8rFm/Smz1jgzjXysi/4aHNM3G2vWnwpGAcy7qWV/jUyiiITMNdbLDmL69plrvL/mhyxXS35X4fdU/r7Mn6/RqvKfd87MlyJ/tsapVuGPKH+Ug7H+WrSYxRFb21j21yaUP1+CWvTXgnSNWcj4hf6a6wn8c+dp+8J5KvIvER5X+Vstyt8q+PP+GuW/kfgTxs+ejeT9tSCaBkHE6hrrry0+xfFiC9eatlDXIOJ1DWFeQWCMhLrWFOoacoQKYooVJNyprtlCXUup0BeoeF2zhbomUQGRyn28uobUedVS51VTnVcNdV6F7TXzqlrXTh+yrn19/qvTNXXN36quOQ/Jb23FP87qWqsn/IY8z575N/pbPhvRrmnXtGtr+A3tmnZNu/bt1LWk6tq/FITw9g=='
DIGEST='af7a2c542dc6fcdf691db68ed5e04d75ed885c354e35ae55f73fdea424df7104'
META=[('hp',(181,387),64)]*2+[('hp',(260,387),96)]+[('hp',(259,387),96)]*2+[('mp',(255,380),96)]+[('mp',(36,380),8)]*7+[('mp',(280,380),None)]+[('mp',(59,380),None)]*3

def cases():
    raw=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    if len(raw)!=876*len(META) or hashlib.sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('final vital evidence digest mismatch')
    for i,(kind,pair,end) in enumerate(META):
        data=raw[i*876:(i+1)*876]
        lo,hi=(np.unpackbits(np.frombuffer(data[j:j+150],np.uint8),count=1200).reshape(12,100).astype(bool) for j in (0,150))
        fills=tuple(np.unpackbits(np.frombuffer(data[j:j+192],np.uint8),count=1530).reshape(10,153).astype(bool) for j in (300,492,684))
        if np.any(hi & ~lo) or any(np.any(a & ~b) for a,b in zip(fills,fills[1:])):raise ValueError('threshold nesting')
        gray=np.zeros(lo.shape,np.uint8);gray[lo]=140;gray[hi]=175
        yield kind,pair,None if end is None else end/153,gray,fills
