"""Offline observed-pair corpus self-check, not held-out recognition accuracy."""
from collections import Counter
from hashlib import sha256
import json
from glyph_core import unpack_mask
from observed_glyph_pairs import observed_index
from observed_numeric_pairs import numeric_index,FIELDS
from observed_target_pairs import index as target_index
from target_pairs_06357 import index as narrow_index
from paired_glyphs import THRESHOLDS,decode_observed_masks


def summarize(indexes,profile,height,gap,thresholds,*,weak_edges=False,expected=()):
    """Test each stored pair against the complete path and independent veto.

    Single-character labels, joined groups and punctuation are counted
    separately. A pair is counted once even if multiple labels own it.
    Corpus labels are used only to score the result, never choose a path.
    """
    a,b,pairs=indexes
    def lookup(p,t,h):return a if t==thresholds[0] else b if t==thresholds[1] else {}
    counts=Counter();labels_seen=set();verified=set();blocked=set();digest=sha256()
    for width,bucket in sorted(pairs.items()):
        for (lo,hi),labels in sorted(bucket.items()):
            names=sorted(labels);labels_seen.update(names)
            low,high=(unpack_mask(raw,height,width) for raw in (lo,hi))
            actual,reason=decode_observed_masks(low,high,profile,gap,lookup,pairs,
                                      thresholds=thresholds,weak_edges=weak_edges)
            status=('wrong' if actual is not None and (len(names)!=1 or actual!=names[0])
                    else 'verified' if actual is not None else reason)
            category=('joined' if any(len(n)>1 for n in names) else
                      'punctuation' if any(not n.isalnum() for n in names) else 'single')
            counts[category,status]+=1
            (verified if status=='verified' else blocked).update(names)
            # Stable corpus-and-result fingerprint, no raw masks in report.
            digest.update(json.dumps([width,lo.hex(),hi.hex(),names,actual,reason],
                          separators=(',',':'),ensure_ascii=True).encode('ascii')+b'\n')
    return dict(pair_count=sum(counts.values()),counts=[
                dict(category=c,outcome=o,count=n) for (c,o),n in sorted(counts.items())],
                observed_labels=sorted(labels_seen),verified_labels=sorted(verified),
                blocked_labels=sorted(blocked),labels_without_verified_pair=sorted(labels_seen-verified),
                missing_expected_labels=sorted(set(expected)-labels_seen),
                expected_without_verified_pair=sorted(set(expected)-verified),
                semantic_sha256=digest.hexdigest())


def audit():
    rows=[]
    def add(name,mode,profile,h,gap,ts,indexes,*,weak=False,expected=()):
        rows.append(dict(profile=name,mode=mode,height=h,**summarize(
            indexes,profile,h,gap,ts,weak_edges=weak,expected=expected)))
    for p in ('adena','consumable'):
        for h in (9,12):
            for temporal in (False,True):
                add(p,'temporal' if temporal else 'baseline',p,h,3,THRESHOLDS[p],
                    observed_index(p,h,temporal))
    for h in (8,10):
        for temporal in (False,True):
            add('target','temporal' if temporal else 'baseline','target',h,3,(160,190),
                target_index(h,temporal))
    for expanded,reviewed,followup,mode in ((False,False,False,'baseline'),
              (True,False,False,'expanded'),(True,True,False,'reviewed'),(True,True,True,'followup')):
        add('target_narrow',mode,'target',8,2,(160,190),narrow_index(expanded,reviewed,followup),weak=True)
    for field,(p,h) in FIELDS.items():
        for temporal,latest,reviewed,followup,mode in (
                (False,False,False,False,'baseline'),(True,False,False,False,'temporal'),
                (True,True,False,False,'expanded'),(True,True,True,False,'reviewed'),
                (True,True,True,True,'followup')):
            add(field+'_numeric',mode,p,h,4,THRESHOLDS[p],
                numeric_index(field,temporal,latest,reviewed,followup),
                expected='0123456789'+(',' if field=='xp' else ''))
    return dict(profiles=rows,scope='Stored-pair self-check only. No independent gameplay accuracy or live authorization. Joined and punctuation categories are mutually exclusive, joined takes precedence. Labels can have both verified and blocked variants.')


if __name__=='__main__':print(json.dumps(audit(),indent=2))
