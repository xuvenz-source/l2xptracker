"""Final 0.63.47 disputed personal loot/consumable rows, exact masks only."""
import base64,zlib,hashlib
import numpy as np
ENCODED='eNrt18FOE0EYwPFvpoNMmwrTDdFiCMxuN+HihejB3oYy6HICPXkU4gMIXjThsMUCW4Nm24Pnhpp48OIjmEgiiYnePBo0PIBHjk5bVEaZdmvagLB72N02k007O7/+twBndaMAuHnkBIALIAIQVe+wcQBfH4o5oMaRMLVjvPEaSuodSsVfl+U74s1+Dpa+LF/NPmLZh5/TC4Xsi3ufCNrMfdCHLlhcJkEkCalgSTEJitzGXmBh6lqufmW2zhxS5YWn2Ks4JIOlF05UXFlGA1bS4vr3KgQZa/q7PZt05yt4uOxM7tL5qrPqrx3sl5k2lNiSVsBn20HVpUVCKxYhbjLDhRApGehTgBzibQGEco4R4RMvwJiRIOQ2DDhSmy+UuIhzYgg9H30ZLNdWl+syj+iKnNkaHxx75ojIN8jvx11HbyHeTpsZaJhJtMzc0M3Yf5rBXFIQqGGG6GbYsWagYSZ0CFNm2EToyiIawMeaQT03Ay0zTDfjG82km2YWa6uLdTmF6JKcSY9fOAVm/Hjl//ed4X3pzFx0M6yLzgioyjmLiDXilTG2mp3hcWdiM3Fnoj+bxZ05x2YeACSM06mbUTvMjJfVOkPrlzC6aRqqdYYIr4h900fQOoOdEVGUpsWndQZlUlzU9wxDtc74wTrjGeMUHHamZUaSgHrItCy1zqykZWJnLF6psRmzmaOd6WTmaGeIoB3NHHamZQbamUHRzUAXZiC6mZ+daZgpZWMzZ2IjCsIecxEQWFJn6mDcFBHUEOZjmFIPcC1rhgVDv/rF+68/3r22yzYQvBpOm8eWfC7WZODIUsrzfdUZ89DCNBuadWTGFsTlt7jrmRehPXaAtiv2bljDdy7zsDppfoJnRQG3vXDEW0CjlHllq80vjF8jSddLcU9sUaL+SZnnILG5id5bucfsHS9k0bcr1/Nt7wPu4sGqi9sbK+2PGTg0U1Bn0c1Ar81AKSWUGdHWDKQ1M9DODHRvJtnJjFqE9IiZwDwH6EnTTP6XmanYzHnvTM/NkJaZDp1JR+8M9KUz0F1n8nFn4s78k5nBiJ2BnnbGOdnObPw2A+ewMz8A9xPAgw=='
DIGEST='c50447ba7388b2f6b5e149e1fa8fb6e2fb288ca6c0b712c49a760ec78f9679f9'
META=(
(2,'item','You have obtained Leather Helmet Design.',('You have obtained Leather Helmet Design.','You have obtained Leather Helmet Gesign.','YOu have obtained Leather Helmet Cesign.')),
(4,'item','You have obtained Leather Helmet Design.',('You have obtained Leather Helmet Design.','You have obtained Leather Helmet Gesign.','You have obtained Leather Helmet Caesiqn.')),
(5,'item','You have obtained Iron Ore.',('You have obtained Iron Cre,','You have obtained Iren Ore,','You haye obtained Iron Cre,')),
(8,'shot','Use Spiritshot: No-Grade.',('Use Spiritshot: No-Grade,','Use Spiritshot: No-Grade,','Use Spiritshot: Nio-Grade,')),
(11,'shot','Use Spiritshot: No-Grade.',('Use Spiritshot: No-Grade,','Use Spiritshot: No-Grade,','Use Spiritshot: Nio-Grade,')),
)
def cases():
    raw=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    h,w=19,345;n=(h*w+7)//8
    if len(raw)!=2*n*len(META) or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError('final loot digest mismatch')
    for i,(source,kind,line,reads) in enumerate(META):
        pair=raw[2*n*i:2*n*(i+1)]
        lo,hi=(np.unpackbits(np.frombuffer(pair[j:j+n],np.uint8),count=h*w).reshape(h,w).astype(bool) for j in (0,n))
        if np.any(hi & ~lo):raise ValueError('threshold nesting')
        row=np.zeros((h,w,3),np.uint8)
        if kind=='item':row[lo]=(0,230,0);row[hi]=(0,255,0)
        else:row[lo]=(0,170,230);row[hi]=(0,170,255)
        yield source,kind,line,row,reads
