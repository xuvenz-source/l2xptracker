"""First 0.63.46 diagnostic bundle (2026-12-06 08:33 UTC).

Only foreground masks and visually checked labels, no player frames or RGB.
The three mana pairs are distinct numeric masks; repeated occupancy variants
are not independent glyph observations. No training or live acceptance.
"""
import base64,zlib
import numpy as np

REWARDS=(
    (1,'adena',(98,),9,162,'eJxrY2BQYACCJgYHBibmdoYGBwYGQQYGDpCYQgOQaJykUCDAwMDWLsh0eMIc5u7KIxsePnDqELEpTDywWMWhQ8incVIGp1JKh8AGVkkjFw6BVgElnkkKTl1sHhOVWNSZVDwmsrEounDMVPkhsKhnkvqJhl8KP4Wf+DRyBDKpuCmwaCxS6WRSYOhQcmkUUnBWOdAp2MM4yaNTKaGDUYkh0MClU6DggpJJ4gOLj7M8+uWY21mEj0+Ucmgi6GwhBQOgs1lwOtujcZIGp5IL0NksgkoQZ7OAnM0EdjYD0NlMJDjboVOwA+xsB7CzFVCdLQVzNgB00mbW'),
    (2,'xp',(237,9),12,202,'eJy10LFKA0EQBuC53TG3CSHsXWHEIo7LFpYRUliuYcFL6Rto6VvMKeIdWHhiaRHwRQRBLH2EewxL9w4Oo0EIgn+3Mwu7/8cABG0UCHmzl0sOkx35mDSTLqyJfFioSCDIRLzc3cqriX84rxH0wMTbE6RcL60rdLgLlUUVDVEWbF2uyOtrbfAe8NIutAEWMId+SnOpcd+rkj76VKYnbwzER3XqixGPI3UqrCPMjK8EgXIDUpUB2AJnXZlwpFVloQhfw0zYLLx5rKfvZgb17PBpEe/Gr6EOXCTLaaxd1+Krz4+I3xbA6+dvXLwh17DlOuu4Ri0XrnIplGojLljhOmi4ehz/meu54er9G9cnuwNTOg=='),
    (3,'xp',(237,9),12,202,'eJy10LFKA0EQBuC53TG3CSJzV6hYxHHZB4iQwnINC15K30BL32KiiHdg4YmlRcAXEQSx9BHuMSyzOTyEiAEF/25nFnb/TwAY2hhQ+mZftMTJrn7MlpMuQswhLkyiEHSmXu5u9dUwPJw3CDSw6fYQeUZz50uKd6F2aBKDuhTnZ4YDXZPFe8BLNyULomAC/ZwnmvAgmAo++lzlJ28CLEdNHsqe7CTmVDnPWNhQKwbjB2xqC7AB3vkqk4RM7aCMX8NCuSK+eUyjdzuGZnz4NE330tdYBy6y+Sgl37X46rMS9dMC5Pv5T1ybLddZx7XVcuEKl/ktF3xypWu4cC3X85Kr929cCxDVUn0='),
    (7,'adena',(99,),9,163,'eJxrY2BQYACCJgYHBibm4wwOQB5HAwMLSEzAAUg4nJwgA+QxLnzisOGJOsPne4U6FhUCC5na+2wsRFI6BJk8Jxj5Mqr4zGQSUQicrOLQzBHIpHBSiUVjQUqnkELSEUEllw4DRS4Fl5fqB1pFUibaubCfb37iP9GKRdGFY6JEg8CijkkqHA0cAi6dTCoObZmNQskSzCoTjVwOCjCxSAQauMwUqPigZJP4wObjPI9+OeZ2Js7HJ/oV2lDc3Y7F3Z0CPEjufoRwtw7c3a5Ad0+EursRxd1OLXB3n0R1txGquxkYIO72bBRSBrlbCOxuAaC7OwUqLiiZJD6w+DgL7u5eBQAs6mZW'),
)
MANA=(
    ((37,367),8/153,8,'eJyNjrENwDAIBDGmSGVBmcpkE7KJR80ojBJLJkoVlK8e3UscQJLWsWFfvQgffHIcFctWYzVUh2sApCIYgM2EbXUhkp0CuF3uln3OreDDCqbVs9KZX1byWkFudQM+eg8/'),
    ((57,367),None,2,'eJyNjjEOgFAIQ4HP4KQwOn28Cd7Eo3oUjqLJJ/mTxE5tmqYPoNDWaaU+PKIccsoI0giXlkWYXWEZiFEp5+Ku4sMrs+6cRfgd4dVzpbXDBxW8VDCp7BeVTiqoqR7wsRCA'),
    ((3,367),None,2,'eJxjYMAHHig8UPwAZQsyCbIIwiQEFAQaDKBsNiY2Pia4hIOggAKUzcjCKMgCYws4Ck5wgHL4ePj4YBJkgAcMeFwFYzMxMRHnKgG4qxgIuAoA7gULvw=='),
)

def masks(h,w,encoded):
    raw=zlib.decompress(base64.b64decode(encoded,validate=True))
    n=(h*w+7)//8
    if len(raw)!=2*n:raise ValueError('Mask length')
    lo,hi=(np.unpackbits(np.frombuffer(raw[i:i+n],np.uint8),count=h*w).reshape(h,w).astype(bool) for i in (0,n))
    if np.any(hi & ~lo):raise ValueError('Threshold nesting')
    return lo,hi

def reward_cases():
    for i,p,label,h,w,data in REWARDS:
        yield i,p,label,*masks(h,w,data)

def mana_cases():
    for label,fraction,count,data in MANA:
        lo,hi=masks(12,100,data)
        gray=np.zeros(lo.shape,np.uint8);gray[lo]=140;gray[hi]=175
        yield label,fraction,count,gray
