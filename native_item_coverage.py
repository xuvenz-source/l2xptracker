"""Offline held-item coverage report; labels only score or locate gaps."""
from collections import Counter,defaultdict
from string import ascii_letters
import re
from glyph_core import unpack_mask
from glyph_gap_audit import audit_pair
from native_item_composition import observations,name_indexes,decode_name,inspect
from paired_glyphs import THRESHOLDS
from shared_item import _item_layout_details
from observed_word_cache import read


def inventory(profile,height,exclude_name=None):
    """Count observations, distinct shapes, and actually decodable groups."""
    sources=set();names=set();records=[]
    for source,name,record in observations(profile):
        if exclude_name is not None and name.casefold()==exclude_name.casefold():continue
        label,h,w,l,r=record
        if h!=height and not (h==9 and height==12):continue
        sources.add(source);names.add(name.casefold());records.append(record)
    idx=name_indexes(profile,height,exclude_name,False)
    a,b,pairs=idx
    labels=set();verified=set();counts=Counter()
    for width,bucket in pairs.items():
        for (lo,hi),owners in bucket.items():
            labels.update(owners)
            low,high=(unpack_mask(bits,height,width) for bits in (lo,hi))
            text,reason=decode_name(low,high,profile,idx)
            if text is not None:
                if owners!={text}:raise ValueError('Conflicting corpus result')
                verified.add(text)
            counts[reason]+=1
    singles={c for c in labels if len(c)==1}
    verified_singles={c for c in verified if len(c)==1}
    return dict(observations=len(records),source_count=len(sources),item_identity_count=len(names),
        distinct_pairs=sum(counts.values()),pair_outcomes=dict(sorted(counts.items())),
        single_labels=sorted(singles),verified_single_labels=sorted(verified_singles),
        missing_letters=sorted(set(ascii_letters)-singles),
        unverified_letters=sorted((singles-verified_singles)&set(ascii_letters)),
        joined_labels=sorted(c for c in labels if len(c)>1),
        verified_joined_labels=sorted(c for c in verified if len(c)>1),
        scope='Stored-pair self-check, not independent recognition accuracy.')


def spelling_possible(text,groups):
    """Can the label string be composed at all? No pixels or path selection."""
    reachable={0}
    for i in range(len(text)):
        if i in reachable:
            reachable.update(i+len(g) for g in groups if g and text.startswith(g,i))
    return len(text) in reachable


def inspect_case(source,profile,name,row):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z]+(?:'s)?(?: [A-Za-z]+(?:'s)?)*",name):
        raise ValueError('Unsupported reviewed name')
    expected=(name+'.').split()
    modes={}
    # Call recognition before using the reference to diagnose word gaps.
    for mode,veto in (('character_only',False),('legacy_veto',True)):
        modes[mode]=inspect(row,profile,lambda h:name_indexes(profile,h,name,veto))
    layout,why=_item_layout_details(row,profile)
    report=dict(source=source,profile=profile,name=name,words=[],modes={})
    for mode,r in modes.items():
        c=r['candidate'];report['modes'][mode]=dict(reason=r['reason'],
            outcome='abstained' if c is None else 'correct' if c==('You',name,1) else 'wrong')
    if layout is None or len(layout[2])!=3+len(expected):
        report['layout']='reference_layout' if layout is not None else why
        report['words']=[dict(expected=w,status='unavailable') for w in expected]
        return report
    low,high,spans=layout;h=low.shape[0]
    idx=name_indexes(profile,h,name,False);a,b,pairs=idx
    labels={label for bucket in pairs.values() for owners in bucket.values() for label in owners}
    t1,t2=THRESHOLDS[profile]
    def lookup(p,t,height):return a if t==t1 else b
    for i,((x,y),word) in enumerate(zip(spans[3:],expected),3):
        lo,hi=low[:,x:y],high[:,x:y]
        isolated=modes['character_only']['words'][i]
        strict=modes['legacy_veto']['words'][i]
        c=isolated['candidate'];s=strict['candidate']
        entry=dict(expected=word,status='correct' if c==word else 'abstained' if c is None else 'wrong',
                   legacy_status='correct' if s==word else 'abstained' if s is None else 'wrong',
                   isolated_reason=isolated['reason'],legacy_reason=strict['reason'])
        if c is None:
            if not spelling_possible(word,labels):
                entry['blocker']='missing_label_composition'
                entry['missing_single_labels']=sorted(set(word)-{g for g in labels if len(g)==1})
            else:entry['blocker']='pixel_or_path'
            entry['gap']=audit_pair(lo,hi,profile,word,lookup)
        elif c==word and s is None:entry['blocker']='legacy_veto'
        report['words'].append(entry)
    report['layout']='verified'
    return report


def summarize(cases):
    details=[inspect_case(*c) for c in cases]
    outcomes=Counter();words=Counter();blockers=Counter();identities=defaultdict(list)
    for row in details:
        identities[row['profile'],row['name'].casefold()].append(row)
        for mode,result in row['modes'].items():outcomes[mode,result['outcome']]+=1
        for w in row['words']:
            words['character_only',w['status']]+=1
            words['legacy_veto',w.get('legacy_status','unavailable')]+=1
            if 'blocker' in w:blockers[w['blocker']]+=1
    identity_outcomes=Counter()
    for rows in identities.values():
        for mode in ('character_only','legacy_veto'):
            states={r['modes'][mode]['outcome'] for r in rows}
            status='wrong' if 'wrong' in states else 'all_correct' if states=={'correct'} else 'mixed' if 'correct' in states else 'all_abstained'
            identity_outcomes[mode,status]+=1
    def grouped(c):
        return {mode:{state:n for (m,state),n in sorted(c.items()) if m==mode}
                for mode in ('character_only','legacy_veto')}
    return dict(rows=len(details),item_identities=len(identities),row_outcomes=grouped(outcomes),
                identity_outcomes=grouped(identity_outcomes),word_outcomes=grouped(words),
                blockers=dict(sorted(blockers.items())),details=details,
                scope='Held identity within staged corpus only; legacy veto may know the item. Reference-based gap suggestions are not training records. Unavailable words remain in denominator.')
