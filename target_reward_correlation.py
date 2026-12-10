"""Read-only timing audit: rendered bar changes and original personal XP events.

A unique observed reward is not a death, individual enemy identity or an
authorized association. No changes to the event ledger or target history.
"""
from bisect import bisect_left,bisect_right
from collections import Counter
from datetime import datetime,timedelta
from target_tracking import clean_target,stamp,MAX_GAP_SECONDS

AFTER_EMPTY=timedelta(seconds=2)


def correlate(changes,events,*,complete_ledger=False):
    if type(complete_ledger) is not bool:raise ValueError('Explicit ledger scope required')
    windows=[];seen=set()
    for row in changes:
        if row['change']!='red_to_empty':continue
        first,last=row['previous_id'],row['id']
        start,end=stamp(row['previous_captured']),stamp(row['captured'])
        name=clean_target(row['name'])
        if (type(first) is not int or type(last) is not int or last!=first+1 or last in seen
                or name is None or not 0<(end-start).total_seconds()<=MAX_GAP_SECONDS
                or type(row['before']) is not int or not 1<=row['before']<=150
                or type(row['after']) is not int or row['after']!=0):
            raise ValueError('Invalid visual transition')
        seen.add(last)
        upper=end+AFTER_EMPTY if end<=datetime.max-AFTER_EMPTY else datetime.max
        windows.append((start,end,upper,row))
    anchors=[];untimed=0
    for index,event in enumerate(events):
        if len(event)!=7:raise ValueError('Invalid original reward event')
        time,kind,actor,_,xp,sp,_=event
        if kind!='xp' or not isinstance(actor,str) or actor.casefold()!='you' or (xp is None and sp is None):continue
        try:t=stamp(time)
        except ValueError:untimed+=1;continue
        anchors.append((t,index,xp,sp))
    anchors.sort(key=lambda a:(a[0],a[1]));times=[a[0] for a in anchors]
    starts=sorted(w[0] for w in windows);ends=sorted(w[2] for w in windows)
    counts=Counter();details=[]
    for start,end,upper,row in windows:
        left,right=bisect_right(times,start),bisect_right(times,upper)
        n=right-left
        detail=dict(previous_id=row['previous_id'],id=row['id'],name=row['name'],
                    nearby_rewards=n,reward_index=None,offset_us=None)
        if untimed:status='untimed_competitor'
        elif not n:status='no_observed_reward'
        elif n>1:status='competing_rewards'
        else:
            t,index,xp,sp=anchors[left]
            # One reward in multiple visual windows is not unique evidence.
            overlap=bisect_left(starts,t)-bisect_left(ends,t)
            valid=lambda v:type(v) is int and v>=0
            if overlap!=1:status='competing_transitions'
            elif not ((xp is None or valid(xp)) and (sp is None or valid(sp))):status='invalid_reward'
            else:
                status='unique_observed_reward' if complete_ledger else 'unique_in_retained_subset'
                delta=t-end
                detail.update(reward_index=index,offset_us=(delta.days*86400+delta.seconds)*1000000+delta.microseconds,
                              reward_fields='complete' if xp is not None and sp is not None else 'partial')
        counts[status]+=1;details.append(dict(detail,status=status))
    return dict(ledger_scope='caller_declared_complete' if complete_ledger else 'incomplete_or_unknown',
                counts=dict(counts),details=details,personal_xp_events=len(anchors)+untimed,untimed_xp_events=untimed,
                scope='Offline timing evidence only; never death, identity, reward assignment or kill authority.')


def main():
    import argparse,json
    from target_labels import read_label_document
    from target_bar_witness_replay import replay
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bundle');p.add_argument('labels');p.add_argument('events',help='JSON array of original reward rows')
    p.add_argument('--complete-ledger',action='store_true',help='Caller declares the supplied ledger complete; never use for selective diagnostics')
    args=p.parse_args()
    with open(args.events,encoding='utf-8') as source:events=json.load(source)
    if not isinstance(events,list):raise ValueError('Expected an original reward row array')
    changes=replay(args.bundle,read_label_document(args.labels))['transitions']['changes']
    print(json.dumps(correlate(changes,events,complete_ledger=args.complete_ledger),indent=2))


if __name__=='__main__':main()
