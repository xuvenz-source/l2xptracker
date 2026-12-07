"""0.63.48 14:57 UTC: exact success controls and retained vital misses.

Both numeric masks and all three colour profiles, 14x100 and 12x155.
These are selected production-compatible controls, not external truth.
"""
import base64,hashlib,zlib
import numpy as np
ENCODED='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'
DIGEST='78cc8039cda7e8c7934d1f4d1990c7d3fa97f2d9381392060dce392eebdb4219'
# End columns from actual geometry decisions, not inferred from digit ratios.
META=[
('success','hp',(217,387),(84,87,87)),
('success','hp',(294,387),(118,118,118)),
('success','hp',(346,387),(139,139,139)),
('success','mp',(74,380),(30,30,30)),
('success','mp',(139,380),(57,57,57)),
('success','mp',(201,380),(82,82,82)),
('success','mp',(302,380),(123,123,123)),
('success','mp',(308,380),(126,126,126)),
]+[('conflict','hp',(258,387),(97,97,98))]*2+[
('conflict','mp',(256,380),(97,97,104))]*4+[
('missing','hp',None,(None,152,154)),
]+[('missing','mp',(63,380),(None,None,None))]*3+[
('missing','mp',(66,380),(None,None,None))]

def cases():
    raw=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    if len(raw)!=1049*len(META) or hashlib.sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('1457 vital evidence digest mismatch')
    for i,(cohort,kind,pair,ends) in enumerate(META):
        data=raw[i*1049:(i+1)*1049]
        lo,hi=(np.unpackbits(np.frombuffer(data[j:j+175],np.uint8),count=1400).reshape(14,100).astype(bool) for j in (0,175))
        fills=tuple(np.unpackbits(np.frombuffer(data[j:j+233],np.uint8),count=1860).reshape(12,155).astype(bool) for j in (350,583,816))
        if np.any(hi & ~lo) or any(np.any(a & ~b) for a,b in zip(fills,fills[1:])):
            raise ValueError('threshold nesting')
        gray=np.zeros(lo.shape,np.uint8);gray[lo]=140;gray[hi]=175
        yield cohort,kind,pair,ends,gray,fills
