"""Read-only target attribution over unique original sessions.

Personal XP/SP rewards are estimated kills, not observed deaths.
A selected target is a temporal association, never exact kill proof.
Adena/item attribution additionally needs a single preceding XP anchor
inside the same confirmed interval, without a competing nearby XP event.
All other personal rewards remain explicitly unattributed.
"""
from bisect import bisect_left,bisect_right
from collections import Counter
from datetime import datetime,timedelta
from fractions import Fraction
from character_identity import clean_character
from target_tracking import stamp,validate_tracking

LOOT_WINDOW=timedelta(seconds=2)

def _amount(value):
    return value if type(value) is int and value>=0 else 0

def session_targets(session_id,data,*,audit=None):
    tracking=validate_tracking(data.get('target_tracking'))
    spans=tracking['spans'] if tracking else []
    intervals=[(stamp(row['start']),stamp(row['end']),row['name']) for row in spans]
    starts=[x[0] for x in intervals]
    def interval(t):
        i=bisect_right(starts,t)-1
        # Boundary equality is intentionally ambiguous.
        return i if i>=0 and starts[i]<t<intervals[i][1] else None
    name=clean_character(data.get('character'))
    mixed=data.get('character_changed') is True
    character=None if mixed else name
    character_key=('named',character.casefold()) if character else ('session',session_id)
    label=character or ('Mixed character session' if mixed else 'Unidentified character')
    rows={}
    def row(target):
        key=target.casefold() if target else None
        if key not in rows:
            rows[key]=dict(character=label,character_key=character_key,target=target,
                           kills=0,xp=0,sp=0,adena=0,loot=Counter(),
                           reward_events=0,observations=0,sessions={session_id},
                           xp_samples=0,sp_samples=0,
                           sources=Counter(),unattributed_reasons=Counter())
        return rows[key]
    for _,_,target in intervals:row(target)['observations']+=1
    source_events=data.get('events',())
    def personal_rows():
        for original_index,e in enumerate(source_events):
            if len(e)!=7:raise ValueError('Invalid reward event')
            if e[2].casefold()!='you' or e[1] not in ('xp','adena','item'):continue
            yield e,original_index

    # Consecutive rewards often share one capture timestamp. Cache only the
    # immediately previous exact string, including invalid string timestamps.
    previous_stamp=None;previous_time=None
    def event_time(value):
        nonlocal previous_stamp,previous_time
        if type(value) is str and value==previous_stamp:return previous_time
        try:t=stamp(value)
        except ValueError:t=None
        if type(value) is str:previous_stamp=value;previous_time=t
        return t

    def personal_events():
        for e,original_index in personal_rows():
            yield event_time(e[0]),e,original_index

    if intervals:
        # Keep every personal XP event as a competing anchor, even a partial
        # or unattributable one. Never depend on OCR delivery order.
        anchor_times=[];untimed_xp=False
        if type(source_events) in (list,tuple):
            # Archived event sequences can be revisited. Retain only XP
            # timestamps rather than a second list of all personal rewards.
            # Validate row structure before emitting any audit decisions.
            anchors=((event_time(e[0]),e) for e,_ in personal_rows()
                     if e[1]=='xp' and (e[4] is not None or e[5] is not None))
            events=personal_events()
        else:
            # Preserve single-pass iterable compatibility.
            events=list(personal_events())
            anchors=((t,e) for t,e,_ in events
                     if e[1]=='xp' and (e[4] is not None or e[5] is not None))
        for t,_ in anchors:
            if t is None:untimed_xp=True
            else:anchor_times.append(t)
        # Preserve duplicates as distinct competing anchors.
        anchor_times.sort()
    else:
        # Legacy and empty-timeline sessions have no eligible target.
        events=personal_events()
        anchor_times=()
        untimed_xp=False
    for t,e,original_index in events:
        _,kind,_,item,q,sp,_=e
        if kind=='xp' and q is None and sp is None:continue
        if kind!='xp' and (type(q) is not int or q<=0):continue
        target=None;source='unattributed'
        reason='invalid_timestamp' if t is None else ('no_tracking' if tracking is None else 'outside_interval')
        at=interval(t) if intervals and t is not None else None
        if kind=='xp' and at is not None:
            target=intervals[at][2];source='target_associated_xp'
        elif kind!='xp' and at is not None and untimed_xp:
            reason='untimed_xp'
        elif kind!='xp' and at is not None:
            lower=t-LOOT_WINDOW if t>=datetime.min+LOOT_WINDOW else datetime.min
            upper=t+LOOT_WINDOW if t<=datetime.max-LOOT_WINDOW else datetime.max
            left=bisect_left(anchor_times,lower)
            right=bisect_right(anchor_times,upper)
            reason='no_nearby_xp' if right==left else 'competing_xp'
            if right-left==1:
                reward_time=anchor_times[left]
                # Strictly after XP, within the same observed interval.
                # Equal timestamps may represent one chat batch, not order.
                reason='nonpreceding_xp' if reward_time>=t else 'different_interval'
                if reward_time<t and interval(reward_time)==at:
                    target=intervals[at][2];source='target_associated_loot'
        result=row(target);result['reward_events']+=1;result['sources'][source]+=1
        if target is None:result['unattributed_reasons'][reason]+=1
        if audit is not None:
            audit(dict(index=original_index,kind=kind,target=target,
                       source=source,reason=reason if target is None else None))
        if kind=='xp':
            result['kills']+=1;result['xp']+=_amount(q);result['sp']+=_amount(sp)
            result['xp_samples']+=type(q) is int and q>=0
            result['sp_samples']+=type(sp) is int and sp>=0
        elif kind=='adena':result['adena']+=q
        else:result['loot'][item]+=q
    return dict(rows=list(rows.values()),tracking_available=tracking is not None,
                saturated=bool(tracking and tracking['saturated']))

def aggregate_targets(originals):
    """Stream (id, payload) pairs; ignore repeated original IDs."""
    result={};seen=set();legacy=0;saturated=0
    for session_id,data in originals:
        if session_id in seen:continue
        seen.add(session_id)
        report=session_targets(session_id,data)
        legacy+=not report['tracking_available'];saturated+=report['saturated']
        for row in report['rows']:
            key=(row['character_key'],row['target'].casefold() if row['target'] else None)
            if key not in result:
                result[key]=row
                continue
            total=result[key]
            for field in ('kills','xp','sp','adena','reward_events','observations','xp_samples','sp_samples'):total[field]+=row[field]
            total['loot'].update(row['loot']);total['sources'].update(row['sources'])
            total['sessions'].update(row['sessions'])
            total['unattributed_reasons'].update(row['unattributed_reasons'])
    return dict(rows=sorted(result.values(),key=lambda r:(r['character'].casefold(),r['target'] is None,(r['target'] or '').casefold(),r['character_key'])),
                sessions=len(seen),legacy_sessions=legacy,saturated_sessions=saturated)

def filter_targets(rows,character='',target='',item='',include_unattributed=True):
    """Case-insensitive substring filters, independently scoped."""
    character=character.strip().casefold();target=target.strip().casefold();item=item.strip().casefold()
    return [r for r in rows if (include_unattributed or r['target'] is not None)
            and character in r['character'].casefold()
            and target in (r['target'] or 'Unattributed').casefold()
            and (not item or any(item in name.casefold() for name in r['loot']))]


REASON_LABELS={
    'invalid_timestamp':'Invalid timestamp',
    'untimed_xp':'Personal XP/SP reward has invalid timestamp',
    'no_tracking':'No target capture',
    'outside_interval':'Outside confirmed target interval',
    'no_nearby_xp':'No nearby personal XP/SP reward',
    'competing_xp':'Multiple nearby XP/SP rewards',
    'nonpreceding_xp':'XP/SP not strictly before loot',
    'different_interval':'XP/SP in a different or unconfirmed interval',
}


def target_row_key(row):
    return (row['character_key'],row['target'].casefold() if row['target'] else None)


def sort_targets(rows, column='character', descending=False):
    """Stable tie order and numeric sorting of counts; never mutate report."""
    def base(r):
        return (r['character'].casefold(),r['target'] is None,
                (r['target'] or '').casefold(),r['character_key'])
    def value(r):
        if column=='character':return r['character'].casefold()
        if column=='target':return (r['target'] or 'Unattributed').casefold()
        if column=='sessions':return len(r['sessions'])
        if column in ('kills','xp','sp','adena'):return r[column]
        raise ValueError('Unknown target history sort')
    return sorted(sorted(rows,key=base),key=value,reverse=descending)


def visible_totals(rows):
    """Totals over matching rows, not the entire archive or matched items only."""
    return {key:sum(r[key] for r in rows) for key in ('kills','xp','sp','adena')}



def association_coverage(rows):
    """Count associated and total reward events across an unfiltered scope.

    XP/SP events are estimated kills, not deaths. Adena/item events are
    counted separately, never combined with XP quantities or item units.
    Character identity keys retain isolation of mixed/unknown sessions.
    """
    def empty():return dict(xp_associated=0,xp_total=0,loot_associated=0,loot_total=0)
    total=empty();characters={}
    for row in rows:
        key=row['character_key']
        if key not in characters:characters[key]=empty()
        xp=row['kills'];loot=row['reward_events']-xp
        associated=row['target'] is not None
        for counts in (total,characters[key]):
            counts['xp_total']+=xp;counts['loot_total']+=loot
            if associated:
                counts['xp_associated']+=xp;counts['loot_associated']+=loot
    return dict(total=total,characters=characters)


def association_text(counts):
    """Explicit event denominators, including zero and partial XP reads."""
    return (f"Associated XP/SP events: {counts['xp_associated']:,}/{counts['xp_total']:,}"
            f" · Adena/item events: {counts['loot_associated']:,}/{counts['loot_total']:,}")


def comparison_metrics(row):
    """Recorded yield, not a drop probability or verified kill rate.

    Partial reward reads are excluded from the respective XP/SP means.
    Adena per estimated kill uses all associated reward events; missing
    attribution may reduce it. Unknown target rows have no enemy metrics.
    """
    if row['target'] is None:return dict(xp=None,sp=None,adena=None)
    def ratio(value,count):
        return Fraction(value,count) if count>0 else None
    return dict(xp=ratio(row['xp'],row['xp_samples']),
                sp=ratio(row['sp'],row['sp_samples']),
                adena=ratio(row['adena'],row['kills']))


def comparison_text(value):
    if value is None:return '—'
    # Integer arithmetic avoids converting large archive totals to float.
    cents=round(value*100)
    return f'{cents//100:,}.{cents%100:02d}'


def loot_yield_rows(row):
    """Exact item names and quantities; units per estimated kill, not drop rate."""
    denom=row['kills'] if row['target'] is not None else 0
    return [(name,qty,Fraction(qty,denom) if denom else None)
            for name,qty in sorted(row['loot'].items(),key=lambda x:(-x[1],x[0].casefold(),x[0]))]


def table_projection(rows):
    """Exact visible values and identity; no archive payload retained."""
    return tuple((target_row_key(row), (row['character'],row['target'] or 'Unattributed',
                *(f"{row[k]:,}" for k in ('kills','xp','sp','adena')),len(row['sessions'])))
                 for row in rows)


def loot_overview(row):
    """Exact top quantity and count without sorting or building all yield ratios."""
    loot=row['loot']
    if not loot:return 0,None
    name,qty=min(loot.items(),key=lambda x:(-x[1],x[0].casefold(),x[0]))
    denom=row['kills'] if row['target'] is not None else 0
    return len(loot),(name,qty,Fraction(qty,denom) if denom else None)


def session_projection(row,labels):
    """One display snapshot, including identities when labels coincide."""
    if row is None:return ()
    ids=sorted(row['sessions'],key=lambda key:(labels[key]['start'],key),reverse=True)
    return tuple((key,f"{labels[key]['start'].replace('T',' ')} · {labels[key]['name']}") for key in ids)


def monster_rollup(rows):
    """Read-only aggregate across character groups of already deduplicated rows.

    Unknown target rewards stay in their own bucket. Never collapse exact
    item spellings or infer names. A session may contribute to several
    monsters, so per-monster session counts are sets, not sums.
    """
    groups={}
    for row in rows:
        key=row['target'].casefold() if row['target'] else None
        if key not in groups:
            groups[key]=dict(character='All matching characters',
                character_key=('monster_scope','all'),target=row['target'],
                kills=0,xp=0,sp=0,adena=0,reward_events=0,observations=0,
                xp_samples=0,sp_samples=0,loot=Counter(),sources=Counter(),
                unattributed_reasons=Counter(),sessions=set(),character_groups=set())
        total=groups[key]
        for field in ('kills','xp','sp','adena','reward_events','observations','xp_samples','sp_samples'):
            total[field]+=row[field]
        for field in ('loot','sources','unattributed_reasons'):
            total[field].update(row[field])
        total['sessions'].update(row['sessions'])
        total['character_groups'].add(row['character_key'])
    return sorted(groups.values(),key=lambda r:(r['target'] is None,(r['target'] or '').casefold()))
