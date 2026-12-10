"""Offline single-glyph gap consolidation for green and blue chat.

Only visually audited fixture transcripts are used. Exact common gaps
must have the same isolated fragment at both thresholds and be repeated
in distinct full-row masks from separate bundles. Leave-one-bundle-out
results are reported separately; no production index is mutated.
"""
from collections import defaultdict
from immutable_glyph_index import mutable_index_copy
import hashlib
import numpy as np
from glyph_gap_audit import audit_pair
from paired_glyphs import THRESHOLDS,profile_index,decode_masks_with_index
from shared_item import _aligned_item_layout
from shared_consumable import _blue_layout


def cases():
    from bundle_06347_1328_green import cases as green
    from bundle_06347_1441_loot import cases as final
    from bundle_06348_1457_chat import cases as accepted
    from bundle_06348_1538_data import cases as snapshot
    for source,expected,row,_ in green():
        yield '1328',source,'item','You have obtained '+expected[1]+'.',row
    for bundle,records in (('1441',final()),('1538',snapshot())):
        for source,kind,line,row,_ in records:
            if kind in ('item','shot'):
                yield bundle,source,'item' if kind=='item' else 'consumable',line,row
    for source,kind,line,row in accepted():
        if kind=='shot':yield '1457',source,'consumable',line,row


def layout(row,profile):
    if profile=='item':return _aligned_item_layout(row,'item')
    result=_blue_layout(row)
    if result is None:return None
    low,high,spans,other=result
    if spans!=other:return None
    return low,high,spans


def row_fingerprint(geometry):
    """Ignore horizontal translation and blank canvas padding.

    Retain exact relative word placement and both foreground masks.
    Include the tight dimensions so packed padding cannot alias shapes.
    """
    if geometry is None:return None
    lo,hi,spans=geometry
    left,right=spans[0][0],spans[-1][1]
    low,high=lo[:,left:right],hi[:,left:right]
    return hashlib.sha256(f'{low.shape[0]}x{low.shape[1]}:'.encode('ascii')
                          +np.packbits(low).tobytes()+np.packbits(high).tobytes()).hexdigest()


def threshold_fingerprints(geometry,profile):
    """Profile-specific identity for each corresponding tight mask.

    A small intensity change can modify one threshold while the other
    remains identical. Such rows are not independent held-out evidence.
    Do not conflate different colour profiles or low/high thresholds.
    """
    if geometry is None:return frozenset()
    lo,hi,spans=geometry
    left,right=spans[0][0],spans[-1][1]
    keys=[]
    for threshold,mask in zip(THRESHOLDS[profile],(lo,hi)):
        tight=mask[:,left:right]
        digest=hashlib.sha256(f'{tight.shape[0]}x{tight.shape[1]}:'.encode('ascii')
                              +np.packbits(tight).tobytes()).hexdigest()
        keys.append((profile,threshold,digest))
    return frozenset(keys)


def held_out_training(records,withheld):
    """Drop training rows sharing either corresponding mask with a holdout.

    Callers still exclude the entire withheld bundle where applicable.
    Exact threshold overlap is only a conservative proxy for shared
    captures; different masks can still come from overlapping snapshots.
    """
    excluded=set()
    for _,_,profile,_,row in withheld:
        excluded.update(threshold_fingerprints(layout(row,profile),profile))
    return [r for r in records if not excluded.intersection(
        threshold_fingerprints(layout(r[4],r[2]),r[2]))]


def collect(records):
    groups=defaultdict(list)
    for bundle,source,profile,line,row in records:
        geometry=layout(row,profile)
        if geometry is None:continue
        lo,hi,spans=geometry;words=line.split()
        if len(words)!=len(spans):continue
        digest=row_fingerprint(geometry)
        threshold_ids=threshold_fingerprints(geometry,profile)
        for word,(a,b) in zip(words,spans):
            low,high=lo[:,a:b],hi[:,a:b]
            report=audit_pair(low,high,profile,word,profile_index)
            if report['status']!='same_review_span':continue
            gap=report['low'];label=gap['expected_fragment']
            if len(label)!=1 or not label.isascii() or not label.isalpha():continue
            x,y=gap['start'],gap['stop']
            masks=(low[:,x:y],high[:,x:y])
            if not all(m[:,0].any() and m[:,-1].any() for m in masks):continue
            key=(profile,lo.shape[0],y-x,label,*(np.packbits(m).tobytes() for m in masks))
            groups[key].append((bundle,source,word,digest,threshold_ids))
    return groups


def independent_sources(sources):
    """Require a cross-bundle pair with neither corresponding mask shared."""
    return any(a[0]!=b[0] and a[3]!=b[3] and a[4].isdisjoint(b[4])
               for i,a in enumerate(sources) for b in sources[i+1:])


def overlay(records):
    """Cross-bundle repeats distinct at both thresholds; every conflict vetoes."""
    groups=collect(records)
    candidates=[]
    proposed=defaultdict(set)
    for (profile,h,w,label,low,high),sources in groups.items():
        keys=tuple((profile,t,h,w,bits) for t,bits in zip(THRESHOLDS[profile],(low,high)))
        # Even one audited conflicting label vetoes a candidate. Do not
        # hide contradictions by dropping observations without repeats.
        for key in keys:proposed[key].add(label)
        if independent_sources(sources):candidates.append((label,keys,sources))
    indexes={};accepted=[]
    for label,keys,sources in candidates:
        if any((profile_index(p,t,h).get(w,{}).get(bits,set())|proposed[key])!={label}
               for key in keys for p,t,h,w,bits in (key,)):continue
        for p,t,h,w,bits in keys:
            if (p,t,h) not in indexes:indexes[p,t,h]=mutable_index_copy(profile_index(p,t,h))
            indexes[p,t,h].setdefault(w,{}).setdefault(bits,set()).add(label)
        p,t,h,w,bits=keys[0]
        accepted.append(dict(profile=p,height=h,width=w,label=label,
                             low=keys[0][-1].hex(),high=keys[1][-1].hex(),
                             sources=[dict(bundle=b,row=s,word=word,digest=digest) for b,s,word,digest,_ in sources]))
    def lookup(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else profile_index(p,t,h)
    return lookup,accepted


def read_words(geometry,profile,lookup):
    if geometry is None:return None
    lo,hi,spans=geometry
    return [decode_masks_with_index(lo[:,a:b],hi[:,a:b],profile,3,lookup)[0]
            for a,b in spans]


def complete(words):
    return ' '.join(words) if words and all(word is not None for word in words) else None


def read(row,profile,lookup):
    return complete(read_words(layout(row,profile),profile,lookup))


def run():
    records=list(cases());lookup,variants=overlay(records)
    by_bundle={}
    overlap_excluded={}
    for b in sorted({r[0] for r in records}):
        withheld=[r for r in records if r[0]==b]
        other=[r for r in records if r[0]!=b]
        training=held_out_training(other,withheld)
        overlap_excluded[b]=len(other)-len(training)
        by_bundle[b]=overlay(training)[0]
    details=[]
    for bundle,source,profile,line,row in records:
        geometry=layout(row,profile)
        words={mode:read_words(geometry,profile,index) for mode,index in
               (('baseline',profile_index),('expanded',lookup),('held_out',by_bundle[bundle]))}
        baseline,expanded,held=(complete(words[mode]) for mode in ('baseline','expanded','held_out'))
        edge=row.copy();edge[0,0]=(0,255,0) if profile=='item' else (0,170,255)
        controls=[read(bad,profile,lookup) for bad in (np.zeros_like(row),row[:,::-1],edge,row[:,:,[1,0,2]])]
        details.append(dict(bundle=bundle,source=source,profile=profile,expected=line,
                            baseline=baseline,expanded=expanded,held_out=held,controls=controls,
                            word_comparison=words))
    return dict(scope='Offline exact full-line strict comparisons. Expanded mode reuses target evidence; held-out mode excludes target bundle and any matching corresponding tight threshold mask in other bundles. Rows differing at both thresholds may still share captures. Candidate repeats must differ at both full-row thresholds; even single-source competing labels veto. No production glyph promotion.',
                variants=variants,held_out_overlap_excluded=overlap_excluded,details=details)


if __name__=='__main__':
    import json
    print(json.dumps(run(),indent=2))
