"""Conservative Sweeper acquisition grammar and native suffix review hints.

Keep the existing item event shape; the complete raw message identifies the
loot source. A native suffix alone cannot establish recipient or quantity.
"""
import re
import hashlib

SUFFIX=re.compile(r' by using sweeper$',re.I)
PREFIX=re.compile(r'(You have|[\w-]{1,40} has) obtained (.+)',re.I)
NUMBER=r'(?:[1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2})'
NAME=re.compile(r"[A-Za-z][A-Za-z0-9 '’().:\-]*")

def clean(text):
    return re.sub(r'\s+',' ',text).strip(' .,;:|')

def hint(text):
    s=clean(text)
    return bool(re.fullmatch(r'sweeper',s,re.I) or re.search(r'\bby using\b',s,re.I)
                or re.search(r'\bobtained\b.*\bsweeper$',s,re.I))

def claim(text):
    """Complete exact grammar only. No inferred recipient, suffix or number."""
    s=clean(text)
    if not SUFFIX.search(s):return None
    m=PREFIX.fullmatch(SUFFIX.sub('',s))
    if not m:return None
    who='You' if m[1].casefold()=='you have' else m[1].rsplit(' ',1)[0]
    name=m[2];qty=1
    stack=re.fullmatch(r'('+NUMBER+r') (.+)',name)
    if stack:
        qty=int(stack[1].replace(',',''))
        name=re.sub(r'\(s\)$','',stack[2],flags=re.I).strip()
    if (not NAME.fullmatch(name) or name.casefold() in ('adena','sp','xp','xp / sp')
            or hint(name) or re.search(r'\(s\)$|\(\s*x?\s*[\d,]+\s*\)$|\s+x\s*[\d,]+$',name,re.I)):
        return None
    return ('item',who,name,qty,0)

def consensus(reads):
    if len(reads)!=3:return None
    values=[claim(text) for text in reads]
    return values[0] if values[0] is not None and all(v==values[0] for v in values) else None

def wrapped_consensus(prefix_reads,continuation_reads):
    """A wrapped reward needs three complete matching claims.

    Call only after verifying adjacent physical rows in one capture.
    Neither partial row can independently authorize an acquisition.
    """
    if len(prefix_reads)!=3 or len(continuation_reads)!=3:return None
    if any(not re.fullmatch(r'.+ by using',re.sub(r'\s+',' ',x).strip(),re.I) for x in prefix_reads):return None
    if any(not re.fullmatch(r'sweeper\.',x.strip(),re.I) for x in continuation_reads):return None
    joined=[p.strip()+' '+c.strip() for p,c in zip(prefix_reads,continuation_reads)]
    return joined[0] if consensus(joined) is not None else None


# Only final words, not character names or full reward rows. Exact paired
# masks from visually checked 0.63.31 rows 03–11,19. Hints route to review;
# they never independently authorize a loot event.
TAILS={
 ('sweeper',10,47,'ecdda9ae9cd9433556b704a2feb82cd95f54f45100bbe59d22a3e53a235d7370','7fc285803213ee03bd5bada24f71fc2e0601e84b085d89b9238fa5f78ef2e7ab'),
 ('sweeper',10,47,'93f4ef3f516a8c6a2ae2ac44206e61c67fa02dbc186ca9f1d72f29bb6dbea063','8a8842f4fec4436eb3fc9f692383f140530693a6302842c75a156e199f656b27'),
 ('sweeper',10,47,'78a7858ae04dba5e066399bf95e8c71c00a952d6320c6bb9dc81805fc621570b','0cb9950cd71c8e91db8ba24efe6dffcb386ade19c70e4dab268609e7b2c2bf1c'),
 ('sweeper',10,47,'78a7858ae04dba5e066399bf95e8c71c00a952d6320c6bb9dc81805fc621570b','8a8842f4fec4436eb3fc9f692383f140530693a6302842c75a156e199f656b27'),
 ('sweeper',10,47,'3270840ed075b1778d79f090c5e8e6bb1f9b71332aa493ce6295613aafb33f3c','7fc285803213ee03bd5bada24f71fc2e0601e84b085d89b9238fa5f78ef2e7ab'),
 ('by using',12,44,'d4667802de99667087ca048ee5a0b167cfa5a6ecf058566d1769df60c1954ada','c49c6ae88ebcebf666018cd48a7c5c6c5e85f1ec22841466e00fcb94c62758e0'),
}

def native_tail(row):
    import numpy as np
    from chat_native import parts
    if getattr(row,'ndim',None)!=3 or row.shape[2]!=3 or not 14<=row.shape[0]<=40 or row.shape[1]>2048:
        return None
    r,g,b=row.transpose(2,0,1)
    masks=[(g>=t)&(r<100)&(b<100) for t in (230,250)]
    for count,label in ((1,'sweeper'),(2,'by using')):
        pairs=[];bounds=None
        for mask in masks:
            if mask[:,0].any() or mask[:,-1].any() or mask[0].any():break
            spans=parts(mask,5)
            if len(spans)<count:break
            left=spans[-count][0];right=spans[-1][1]
            ys=np.flatnonzero(mask[:,left:right].any(1))
            if not len(ys):break
            top,bottom=int(ys[0]),int(ys[-1])+1
            current=(top,bottom,left,right,len(spans))
            if bounds is not None and bounds!=current:break
            bounds=current
            h,w=bottom-top,right-left
            if (h,w)!=((10,47) if label=='sweeper' else (12,44)):break
            pairs.append(hashlib.sha256(np.packbits(mask[top:bottom,left:right]).tobytes()).hexdigest())
        if len(pairs)==2 and (label,h,w,*pairs) in TAILS:
            return 'continuation' if label=='sweeper' and bounds[-1]==1 else label
    return None
