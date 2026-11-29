"""Synthetic history table benchmark; no real saved data."""
import argparse,json,time
from pathlib import Path
from history import Archive

def run(sessions=100,events=150,groups=20):
    ts='2026-01-01T00:00:00';records={}
    for i in range(sessions):
        k=str(i);data=dict(start=ts,end=ts,seconds=600,events=[(ts,'xp','You','XP / SP',100,5,'') if j%2==0 else (ts,'adena','You','Adena',50,0,'') for j in range(events)],raw=[],reviews=[],next_review=1,gaps=0,complete=True)
        records[k]=dict(id=k,name=k,kind='original',data=data)
    for i in range(groups):
        k='g'+str(i);records[k]=dict(id=k,name=k,kind='merged',data=dict(sources=[str(j) for j in range(i%max(1,sessions-10),min(sessions,i%max(1,sessions-10)+10))]))
    arc=Archive.__new__(Archive)
    start=time.perf_counter()
    full={i:arc.summary(i,records) for i in records};full_ms=(time.perf_counter()-start)*1000
    start=time.perf_counter()
    fast=arc.table_summaries(records);table_ms=(time.perf_counter()-start)*1000
    for k,s in fast.items():
        for key in ('seconds','start','kills','pending','complete','sources'):
            if s[key]!=full[k][key]:raise AssertionError((k,key))
        for key in (('You','XP / SP'),('You','Adena')):
            if s['totals'][key]!=full[k]['totals'][key]:raise AssertionError((k,key))
    return dict(scope='Synthetic in-memory summary computation, excluding disk and UI',sessions=sessions,events_per_session=events,groups=groups,full_ms=round(full_ms,2),table_ms=round(table_ms,2),equal_table_values=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args()
    s=json.dumps(run(),indent=2);print(s)
    if a.output:a.output.write_text(s+'\n',encoding='utf-8')
