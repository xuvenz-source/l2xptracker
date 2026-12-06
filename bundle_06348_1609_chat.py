"""Final 0.63.48 chat evidence, 16:09 UTC. Visually checked original rows.
Exact paired masks only; source IDs refer to the final OCR archive.
"""
import base64,hashlib,zlib
import numpy as np

ENCODED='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'
DIGEST='df4fb8b9dc47ac6db681203ba18fa5e38ccffb8cb596d31656bdbfa7a8df6226'
S='Use Spiritshot: No-Grade.'
N='Use Spiritshot: No-Grade,'
H='Use Spiritshot: Ho-Grade,'
I='Use Spiritshot: Nio-Grade,'
X='You have acquired 559 XP and 25 SP.'
P='You have acquired 559 XP and 25 SP,'
META=[
('shot',S,(I,N,H)),('shot',S,(N,N,I)),('shot',S,(N,N,I)),
('xp',X,(P,'YOU have acquired 459 XP and 25 SP,','YOU Haye acquired 559 XP and 25 SP,',P,X)),
('shot',S,(N,N,N)),('shot',S,(N,N,I)),('shot',S,(N,N,H)),
('shot',S,(N,N,I)),('shot',S,(N,N,I)),('shot',S,(N,N,I)),('shot',S,(N,N,H)),
('xp',X,(P,'YOu have acquired 459 XP and 25 SP,','YOu have acquired 559 XP and 25 SP.',P,X)),
]+[('xp',X,())]*4+[
('adena','You have obtained 129 Adena.',('You haye obtained 129 Adena.','You have obtained 129 Adena,')),
('adena','You have obtained 103 Adena.',('You have obtained 103 Adena.','You have obtained 103 Adena,')),
('adena','You have obtained 124 Adena.',('You haye obtained 124 Adena.','You heave obtained 124 Adena,')),
('adena','You have obtained 107 Adena.',('You haye obtained 107 Adena.','You have obtained 10/7 Adena,','You haye obtained 107 Adena.')),
]+[('adena',f'You have obtained {n} Adena.',()) for n in (117,150,118,145,135,157,115,128)]

def cases():
    data=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    if len(data)!=1640*len(META) or hashlib.sha256(data).hexdigest()!=DIGEST:raise ValueError('1609 evidence digest')
    for i,(kind,line,reads) in enumerate(META):
        pair=data[i*1640:(i+1)*1640]
        lo,hi=(np.unpackbits(np.frombuffer(pair[j:j+820],np.uint8),count=6555).reshape(19,345).astype(bool) for j in (0,820))
        if np.any(hi & ~lo):raise ValueError('threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        low,high={'xp':((235,0,235),(255,0,255)),'shot':((0,170,230),(0,170,255)),'adena':((180,180,0),(255,255,0))}[kind]
        row[lo]=low;row[hi]=high
        yield i+1,kind,line,row,reads
