"""Offline bounded GUI handle-change audit of retained resource reports."""
import argparse,json
from datetime import datetime
from collections import Counter
from compare_resource_reports import load_report,MAX_SAMPLES,number,count

COLUMNS=('gdi_objects','user_objects')
CONTEXT=('state','capture_state','hud_enabled','globes_configured')
LIMIT=16

def timestamp(value):
    try:
        t=datetime.fromisoformat(value)
        return t if t.tzinfo is not None and t.utcoffset() is not None else None
    except (TypeError,ValueError,OverflowError):return None

def audit(report):
    rows=report.get('samples');columns=report.get('gui_resource_columns')
    if not isinstance(rows,list) or len(rows)>MAX_SAMPLES:raise ValueError('Invalid retained timeline')
    if columns is None:
        return dict(available=False,reason='no_gui_columns',retained_samples=len(rows))
    if (not isinstance(columns,list) or len(columns)!=2 or set(columns)!=set(COLUMNS)):
        raise ValueError('Unsupported GUI resource columns')
    output={}
    for name in COLUMNS:
        index=columns.index(name)
        prior=None;first=last=None;events=[];changes=Counter();valid=missing=unpaired=0
        for i,row in enumerate(rows):
            if not isinstance(row,dict):raise ValueError('Invalid sample')
            values=row.get('gui_objects')
            value=values[index] if isinstance(values,list) and len(values)==len(columns) else None
            at=timestamp(row.get('at'))
            ms=row.get('interval_ms')
            if not count(value) or at is None:
                missing+=1;prior=None;continue
            valid+=1
            if first is None:first=value
            last=value
            context=tuple(row.get(k) for k in CONTEXT)
            # Never bridge unknown readings, clock reversals or missing
            # retained intervals. Actual timestamps are millisecond rounded.
            if prior is not None and number(ms) and ms>0:
                old_time,old_value,old_context=prior
                elapsed=(at-old_time).total_seconds()*1000
                if elapsed>0 and abs(elapsed-ms)<=max(5,ms*.02):
                    delta=value-old_value
                    changes['up' if delta>0 else 'down' if delta<0 else 'unchanged']+=1
                    if delta:
                        events.append(dict(index=i,elapsed_seconds=round(elapsed/1000,3),
                            before=old_value,after=value,delta=delta,
                            same_context=context==old_context,
                            state=row.get('state') if row.get('state') in ('tracking','paused','idle','draining') else None,
                            capture_state=row.get('capture_state') if row.get('capture_state') in (
                                'SESSION ACTIVE','CHAT HIDDEN','CHAT READY','WAITING FOR CHAT','SYNCING CHAT') else None))
                else:unpaired+=1
            else:unpaired+=1
            prior=(at,value,context)
        output[name]=dict(valid_samples=valid,missing_samples=missing,
                          unpaired_endpoints=unpaired,first=first,last=last,
                          net_observed_change=last-first if valid>=2 else None,
                          increases=changes['up'],decreases=changes['down'],unchanged=changes['unchanged'],
                          largest_changes=sorted(events,key=lambda e:(-abs(e['delta']),e['index']))[:LIMIT])
    return dict(available=True,retained_samples=len(rows),handles=output,
                scope='Adjacent valid retained endpoints only; gaps excluded from change events. Net change is first to last observed count, not a sum of adjacent events. Context equality is not causation or proof of a leak. No window titles or native handle identities.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report');args=p.parse_args()
    try:result=audit(load_report(args.report))
    except (ValueError,TypeError,OSError):p.exit(2,'Invalid GUI resource report.\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
