"""Offline localisation of missing glyph spans against verified transcripts.

This is a research tool, not a recogniser. The transcript is a human
label from a reserved fixture, never an OCR candidate or a runtime input.
A unique gap is a suggestion for visual review only; it never populates
an index. Competing explanations remain unresolved.
"""
import numpy as np
from glyph_core import distinct_spellings
from paired_glyphs import THRESHOLDS,profile_index
from paired_reward_glyphs import _reward_geometry
from historical_glyph_batch2 import build_indexes,reward_cases,word_cases
from historical_glyph_training import observations,EARLIER_XP
from historical_context_data import observations as context_observations

def audit_mask(mask,index,expected):
    mask=np.asarray(mask,dtype=bool)
    if (mask.ndim!=2 or mask.shape[0] not in (9,12)
            or not 1<=mask.shape[1]<=128 or not isinstance(expected,str)
            or not 1<=len(expected)<=128):
        return dict(status='geometry')
    ink=mask.any(0)
    if not (ink[0] and ink[-1]):return dict(status='boundary')
    def read(fragment):
        return distinct_spellings(fragment,index,ordered_widths=True)
    full=read(mask)
    if full==(expected,):return dict(status='verified')
    if len(full)>1:return dict(status='competing_spellings')
    if full:return dict(status='conflicting_spelling')
    # Enumerate actual foreground-run boundaries, never crop through ink.
    starts=np.flatnonzero(ink & ~np.r_[False,ink[:-1]]).tolist()
    stops=(np.flatnonzero(ink & ~np.r_[ink[1:],False])+1).tolist()
    n=len(starts);prefix={0:''};suffix={n:''}
    for i in range(1,n):
        if not 1<=starts[i]-stops[i-1]<=3:continue
        before=read(mask[:,:stops[i-1]])
        if len(before)==1 and expected.startswith(before[0]):
            prefix[i]=before[0]
        after=read(mask[:,starts[i]:])
        if len(after)==1 and expected.endswith(after[0]):
            suffix[i]=after[0]
    best=None;gaps=[]
    for i,left in prefix.items():
        for j,right in suffix.items():
            if j<=i or not (left or right):continue
            count=len(expected)-len(left)-len(right)
            if not 1<=count<=3:continue
            a,b=starts[i],stops[j-1]
            if b-a>24:continue
            if best is not None and count>best:continue
            # A gap must truly be unrecognised, not a known competing
            # spelling that happens to disagree with the transcript.
            if read(mask[:,a:b]):continue
            if best is None or count<best:
                best=count;gaps=[]
            gaps.append(dict(start=a,stop=b,expected_fragment=expected[len(left):len(left)+count],
                             anchored_prefix_chars=len(left),anchored_suffix_chars=len(right)))
    if not gaps:return dict(status='unlocated')
    gaps.sort(key=lambda g:(g['start'],g['stop'],g['expected_fragment']))
    if len(gaps)!=1:return dict(status='ambiguous_gap',explanations=len(gaps),examples=gaps[:2])
    return dict(status='review_gap',**gaps[0])

def audit_pair(low,high,profile,expected,lookup):
    low=np.asarray(low,dtype=bool);high=np.asarray(high,dtype=bool)
    if (profile not in THRESHOLDS or low.ndim!=2 or low.shape!=high.shape
            or low.shape[0] not in (9,12) or not 1<=low.shape[1]<=128
            or np.any(high & ~low)):
        return dict(status='geometry')
    t1,t2=THRESHOLDS[profile];h=low.shape[0]
    a=audit_mask(low,lookup(profile,t1,h),expected)
    b=audit_mask(high,lookup(profile,t2,h),expected)
    same=(a.get('status')==b.get('status')=='review_gap'
          and all(a.get(k)==b.get(k) for k in ('start','stop','expected_fragment')))
    return dict(status='same_review_span' if same else 'threshold_reports',
                low=a,high=b)

def run_gap_audit():
    # These labels were visually confirmed against raw archival rows.
    # Neither the reserved word nor the reserved reward masks are training.
    focus={
        '20261204T092823610382/row-09':(0,'You'),
        '20261204T092823610382/row-10':(2,'obtained'),
    }
    cases=[]
    for source,profile,row,_ in reward_cases():
        if source not in focus:continue
        i,expected=focus[source];geometry,reason=_reward_geometry(row,profile)
        if geometry is None:raise ValueError('Reserved fixture geometry changed: '+reason)
        low,high,spans=geometry;a,b=spans[i]
        cases.append((source,profile,expected,low[:,a:b],high[:,a:b]))
    for source,profile,expected,low,high in word_cases():
        if source=='20261204T092823610382/row-01' and profile=='item' and expected=='Ore.':
            cases.append((source,profile,expected,low,high))
    entries=tuple(observations())+tuple((s,'xp',l,h,w,lo,hi) for s,l,h,w,lo,hi in EARLIER_XP)+tuple(context_observations())
    indexes,_=build_indexes(entries)
    def expanded(p,t,h):
        key=(p,t,h)
        return indexes[key] if key in indexes else profile_index(*key)
    return dict(scope='Offline localisation against independently checked labels. Suggested missing spans are not verified characters and must not be added to the library automatically.',
                cases=len(cases),details=[dict(source=s,profile=p,expected=e,
                      baseline=audit_pair(lo,hi,p,e,profile_index),
                      expanded=audit_pair(lo,hi,p,e,expanded)) for s,p,e,lo,hi in cases])


def audit_personal_item(row,profile,transcript):
    """Locate strict word failures in a visually labelled personal item row.

    The label only scores the decoder and locates review spans. It cannot
    supply missing glyphs, select a candidate, or authorize live credit.
    """
    from shared_item import _aligned_item_layout, _singular_line
    from item_quantity import claim
    from paired_glyphs import paired_word_details
    if not isinstance(transcript,str) or not 1<=len(transcript)<=256:
        return dict(status='reference_grammar',tokens=[])
    parsed=claim(transcript)
    if parsed[1] is None or _singular_line(profile,(transcript,parsed)) is None:
        return dict(status='reference_grammar',tokens=[])
    geometry=_aligned_item_layout(row,profile)
    if geometry is None:return dict(status='layout',tokens=[])
    low,high,spans=geometry
    expected=transcript.split()
    if len(spans)!=len(expected):return dict(status='reference_layout',tokens=[])
    tokens=[]
    for i,((a,b),word) in enumerate(zip(spans,expected)):
        lo,hi=low[:,a:b],high[:,a:b]
        value,reason=paired_word_details(lo,hi,profile)
        status='verified' if value==word else 'abstained' if value is None else 'conflicting'
        entry=dict(position=i,role='prefix' if i<3 else 'item_name',
                   status=status,reason=reason,expected=word)
        if status!='verified':entry['gap']=audit_pair(lo,hi,profile,word,profile_index)
        tokens.append(entry)
    return dict(status='verified' if all(t['status']=='verified' for t in tokens) else 'unresolved',
                tokens=tokens)
