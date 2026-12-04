"""Synthetic history table benchmark; no real saved data."""
import argparse,json,time,tempfile,tracemalloc,gc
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

def measured(call):
    """Trace only this call's Python allocations, not native SQLite/Tk memory."""
    gc.collect()
    if tracemalloc.is_tracing():raise RuntimeError('Run this benchmark without an existing allocation trace.')
    tracemalloc.start()
    start=time.perf_counter()
    try:
        result=call()
        elapsed=time.perf_counter()-start
        retained,peak=tracemalloc.get_traced_memory()
    finally:tracemalloc.stop()
    return result,dict(traced_retained_bytes=retained,traced_peak_bytes=peak,
                       elapsed_with_tracing_ms=round(elapsed*1000,2))


def run_archive(sessions=60,events=1000,groups=12):
    """Compare the prior full History model with the streamed model on disk."""
    if sessions<2 or events<1 or groups<1:raise ValueError('Use at least two sessions, one event and one group.')
    ts='2026-01-01T00:00:00'
    with tempfile.TemporaryDirectory() as directory:
        arc=Archive(Path(directory)/'synthetic.sqlite3')
        for i in range(sessions):
            rows=[(ts,'xp','You','XP / SP',100,5,'You have acquired 100 XP and 5 SP.')
                  if j%2==0 else (ts,'adena','You','Adena',50,0,'You have earned 50 Adena.')
                  for j in range(events)]
            payload=dict(start=ts,end=ts,seconds=600,events=rows,
                         raw=[(row[0],'parsed',row[6]) for row in rows],
                         reviews=[],next_review=1,gaps=0,complete=True)
            arc.save(str(i),'Session '+str(i),payload)
        del payload,rows
        selected=None
        span=min(sessions,10)
        for i in range(groups):
            selected=arc.merge([str(j) for j in range(i%max(1,sessions-span+1),i%max(1,sessions-span+1)+span)],'Report '+str(i))
        folder=arc.create_folder('Farming')
        arc.move_entries([selected],folder)
        def old_overview():
            records=arc.organised_records()
            return records,arc.table_summaries(records)
        (records,expected),old=measured(old_overview)
        structure={k:dict(v,data={} if v['kind']=='original' else v['data']) for k,v in records.items()}
        del records
        (compact,actual),new=measured(arc.overview)
        if compact!=structure or actual!=expected:raise AssertionError('Archive overview parity failed')
        del compact,actual,expected,structure
        full,detail_old=measured(lambda:arc.summary(selected))
        expected={k:v for k,v in full.items() if k not in ('data','events','raw')}
        del full
        compact,detail_new=measured(lambda:arc.summary(selected,include_payload=False))
        if compact!=expected:raise AssertionError('Selected detail parity failed')
        return dict(scope='Synthetic SQLite archive; Python allocations traced within calls, not process working set. Timing includes tracing overhead and filesystem cache effects.',
                    sessions=sessions,events_per_session=events,groups=groups,selected_group_originals=span,
                    overview=dict(previous_full=old,streamed=new,equal_table_values=True),
                    selected_detail=dict(full_payload=detail_old,aggregate_only=detail_new,equal_report_values=True))


from collections import Counter
from archive_health import group_cycles

def _eager_group_issues(sessions,groups):
    """Validate each group's source membership once, even for shared children."""
    issues=Counter();edges={};source_sets={}
    for key,data in groups.items():
        sources=data.get('sources')
        if not isinstance(sources,list) or any(not isinstance(s,str) for s in sources):
            source_sets[key]=None
        else:
            # Empty child source lists were accepted by the child-reference
            # check; their own group still fails invalid_group_sources below.
            source_sets[key]=set(sources)
    for key,data in groups.items():
        sources=data.get('sources');source_set=source_sets[key]
        if source_set is None or not sources:
            issues['invalid_group_sources']+=1;continue
        if len(sources)!=len(source_set):issues['duplicate_group_sources']+=1
        if any(sessions.get(s)!='original' for s in source_set):issues['missing_or_invalid_source']+=1
        children=data.get('children',sources)
        if not isinstance(children,list) or any(not isinstance(c,str) for c in children):
            issues['invalid_group_children']+=1;continue
        if len(children)!=len(set(children)):issues['duplicate_group_children']+=1
        edges[key]=[c for c in children if c in groups]
        for child in children:
            if child in groups:
                child_set=source_sets[child]
                valid=child_set is not None and child_set<=source_set
            else:
                valid=sessions.get(child)=='original' and child in source_set
            if not valid:issues['invalid_group_child_reference']+=1
    issues['group_cycle_back_targets']=len(group_cycles(edges))
    return issues



def run_group_validation(originals=500,parents=40):
    """Compare group membership validation using the 0.63.42 algorithm."""
    from collections import Counter
    from archive_health import group_issues,group_cycles
    if originals<1 or parents<1:raise ValueError('Use positive source and parent counts.')
    ids=[str(i) for i in range(originals)]
    groups={'shared':dict(sources=list(ids),children=list(ids))}
    for i in range(parents):
        groups['parent-'+str(i)]=dict(sources=list(ids),children=['shared',*ids])
    sessions=dict.fromkeys(ids,'original');sessions.update(dict.fromkeys(groups,'merged'))
    def previous():
        issues=Counter();edges={}
        for key,data in groups.items():
            sources=data.get('sources')
            if not isinstance(sources,list) or not sources or any(not isinstance(s,str) for s in sources):
                issues['invalid_group_sources']+=1;continue
            if len(sources)!=len(set(sources)):issues['duplicate_group_sources']+=1
            if any(sessions.get(s)!='original' for s in sources):issues['missing_or_invalid_source']+=1
            children=data.get('children',sources)
            if not isinstance(children,list) or any(not isinstance(c,str) for c in children):
                issues['invalid_group_children']+=1;continue
            if len(children)!=len(set(children)):issues['duplicate_group_children']+=1
            edges[key]=[c for c in children if c in groups]
            for child in children:
                child_sources=groups.get(child,{}).get('sources') if child in groups else [child] if sessions.get(child)=='original' else None
                if not isinstance(child_sources,list) or any(not isinstance(c,str) for c in child_sources) or not set(child_sources)<=set(sources):
                    issues['invalid_group_child_reference']+=1
        issues['group_cycle_back_targets']=len(group_cycles(edges))
        return issues
    # Preserve the initial 0.63.43 implementation as a benchmark baseline.
    expected,old=measured(previous)
    eager,eager_metrics=measured(lambda:_eager_group_issues(sessions,groups))
    actual,new=measured(lambda:group_issues(sessions,groups))
    if expected!=eager or expected!=actual or any(actual.values()):raise AssertionError('Group validation parity failed')
    return dict(scope='Synthetic in-memory group validation only; traced Python allocations and tracing-inclusive timings, not process working set.',
                originals=originals,parents=parents,child_links=sum(len(g['children']) for g in groups.values()),
                previous=old,eager_source_sets=eager_metrics,reused_source_sets=new,equal_issue_counts=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);a=p.parse_args()
    result=run()
    result['archive_memory']=run_archive()
    result['group_validation']=run_group_validation()
    s=json.dumps(result,indent=2);print(s)
    if a.output:a.output.write_text(s+'\n',encoding='utf-8')
