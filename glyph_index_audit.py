"""Offline compiled glyph inventory audit; no OCR or reward authorization.

Compare semantic fingerprints across versions before changing recognition
libraries. Counts describe compiled shape entries, not capture accuracy.
"""
import hashlib,json
from collections import Counter
from chat_glyphs import inventory,glyph_index
from paired_glyphs import THRESHOLDS,profile_index
from item_glyphs import glyph_index as item_index,descender_index


def index_summary(index):
    """Order-independent semantic fingerprint with explicit label boundaries."""
    digest=hashlib.sha256();groups=Counter();entries=0;conflicts=0
    for width,bucket in sorted(index.items()):
        for bits,labels in sorted(bucket.items()):
            names=tuple(sorted(labels));groups[names]+=1;entries+=1
            conflicts+=len(names)>1
            record=json.dumps([width,bits.hex(),names],ensure_ascii=True,separators=(',',':'))
            digest.update(record.encode('ascii'));digest.update(b'\n')
    return dict(shapes=entries,conflicting_shapes=conflicts,distinct_label_sets=len(groups),
                semantic_sha256=digest.hexdigest())


def audit():
    # The cache capacities are bounded; inspect every profile one at a
    # time, rather than keeping every compiled index alive simultaneously.
    rows=[]
    def add(name,height,index,**context):
        rows.append(dict(index=name,height=height,**context,**index_summary(index)))
    for h in (9,12):
        for excluded in (None,*inventory()):
            add('pooled',h,glyph_index(h,excluded),excluded_profile=excluded)
        for profile,thresholds in THRESHOLDS.items():
            for t in thresholds:add('paired',h,profile_index(profile,t,h),profile=profile,threshold=t)
    for t in (230,250):
        add('item',9,item_index(t),threshold=t)
        add('item_descender',12,descender_index(t),threshold=t)
    return dict(schema=1,scope='Offline compiled glyph semantics. Not distinct physical captures or gameplay accuracy.',
                indexes=rows,totals=dict(indexes=len(rows),shapes=sum(r['shapes'] for r in rows),
                                         conflicting_shapes=sum(r['conflicting_shapes'] for r in rows)))


if __name__=='__main__':print(json.dumps(audit(),indent=2))
