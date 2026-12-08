"""Offline resource-report comparison by observed capture state.

No OCR, private session data, live process access or writes to source reports.
Comparisons are descriptive, not a controlled performance experiment.
"""
import argparse,json,math,zipfile
from collections import defaultdict
from pathlib import Path

MAX_REPORT_BYTES=32*1024*1024
MAX_SAMPLES=7200
MAX_BUNDLE_BYTES=128*1024*1024
RESOURCE_MEMBER='l2-resource-diagnostics.json'

def number(value):
    return type(value) in (float,int) and math.isfinite(value) and value>=0

def count(value):
    return type(value) is int and value>=0

def load_report(path):
    path=Path(path)
    size=path.stat().st_size
    if path.suffix.lower()=='.zip':
        if not 0<size<=MAX_BUNDLE_BYTES:raise ValueError('Unsupported diagnostic bundle size')
        with zipfile.ZipFile(path) as archive:
            entries=archive.infolist()
            if len(entries)>1024 or len({i.filename for i in entries})!=len(entries):
                raise ValueError('Invalid or duplicate diagnostic bundle members')
            try:info=archive.getinfo(RESOURCE_MEMBER)
            except KeyError:raise ValueError('Bundle has no resource diagnostics') from None
            if info.is_dir() or info.flag_bits&1 or not 0<info.file_size<=MAX_REPORT_BYTES:
                raise ValueError('Invalid resource report member')
            with archive.open(info) as member:data=member.read(MAX_REPORT_BYTES+1)
            if len(data)!=info.file_size or len(data)>MAX_REPORT_BYTES:
                raise ValueError('Resource report member size mismatch')
    else:
        if not 0<size<=MAX_REPORT_BYTES:raise ValueError('Unsupported resource report size')
        with path.open('rb') as source:data=source.read(MAX_REPORT_BYTES+1)
        if len(data)>MAX_REPORT_BYTES:raise ValueError('Resource report exceeds limit')
    return json.loads(data.decode('utf-8'))

def summarize(report):
    if not isinstance(report,dict) or type(report.get('schema')) is not int or report['schema']!=1:
        raise ValueError('Unsupported resource report schema')
    samples=report.get('samples')
    columns=report.get('ocr_activity_columns',[])
    if (not isinstance(samples,list) or len(samples)>MAX_SAMPLES
            or not isinstance(columns,list) or len(columns)>32
            or any(not isinstance(c,str) or not c for c in columns)
            or len(set(columns))!=len(columns)):
        raise ValueError('Invalid retained samples or activity columns')
    threshold=report.get('spike_threshold_core_pct')
    cadence=report.get('interval_target_ms')
    # Older recent snapshots omit the spike threshold. CPU comparisons
    # remain useful, but never infer an unrecorded spike policy.
    legacy_snapshot=('window_start' in report and 'window_end' in report
                     and 'spike_threshold_core_pct' not in report)
    if (not number(cadence) or cadence<=0 or
            (not legacy_snapshot and not number(threshold))):
        raise ValueError('Invalid sampling policy')
    groups=defaultdict(list);invalid=0;transitions=0
    for row in samples:
        if (not isinstance(row,dict) or not number(row.get('interval_ms'))
                or row['interval_ms']<=0 or not number(row.get('cpu_core_pct'))):
            invalid+=1;continue
        if row.get('context_stable') is False:
            transitions+=1;invalid+=1;continue
        # Mixed endpoints are not comparable with known steady states.
        state=row.get('interval_state')
        capture=row.get('capture_state')
        hud=row.get('hud_enabled')
        globes=row.get('globes_configured')
        # Actual idle/draining reports have no chat capture state.
        if state in ('idle','draining') and capture is None:capture='NOT RUNNING'
        if (state not in ('tracking','paused','idle','draining') or not isinstance(capture,str)
                or type(hud) is not bool or type(globes) is not bool):
            invalid+=1;continue
        groups[(state,capture,hud,globes)].append(row)
    result={}
    for key,rows in groups.items():
        seconds=sum(r['interval_ms'] for r in rows)/1000
        cpu=sum(r['cpu_core_pct']*r['interval_ms'] for r in rows)/1000/seconds
        known_spikes=[r['cpu_spike'] for r in rows if type(r.get('cpu_spike')) is bool]
        activity={}
        for i,name in enumerate(columns):
            valid=[(r['ocr_completed'][i],r['interval_ms']/1000) for r in rows
                   if isinstance(r.get('ocr_completed'),list) and len(r['ocr_completed'])==len(columns)
                   and count(r['ocr_completed'][i])]
            activity[name]=dict(calls=sum(n for n,_ in valid),known_seconds=round(sum(s for _,s in valid),3),
                                missing_samples=len(rows)-len(valid))
        known_delays=[r['sampling_delayed'] for r in rows if type(r.get('sampling_delayed')) is bool]
        queue=[r['queue_batches'] for r in rows if count(r.get('queue_batches'))]
        memory=[r['ram_bytes'] for r in rows if count(r.get('ram_bytes'))]
        from statistics import median
        result[key]=dict(samples=len(rows),matching_context_endpoints=sum(r.get('context_stable') is True for r in rows),
                         unknown_context_endpoints=sum(r.get('context_stable') is not True for r in rows),seconds=round(seconds,3),average_core_pct=round(cpu,3),
                         delayed_samples=sum(known_delays),delay_known_samples=len(known_delays),
                         queue_known_samples=len(queue),queue_nonempty_samples=sum(v>0 for v in queue),
                         queue_peak=max(queue,default=None),ram_known_samples=len(memory),
                         ram_median_bytes=median(memory) if memory else None,
                         ram_peak_bytes=max(memory,default=None),
                         peak_core_pct=max(r['cpu_core_pct'] for r in rows),
                         spike_samples=sum(known_spikes),spike_known_samples=len(known_spikes),
                         activity=activity)
    return dict(version=report.get('version'),logical_cpus=report.get('logical_cpus'),
                interval_target_ms=cadence,spike_threshold_core_pct=threshold,
                retained_samples=len(samples),excluded_samples=invalid,excluded_context_changes=transitions,groups=result)

def compare(before,after):
    a=summarize(before);b=summarize(after)
    same_spike_policy=(a['spike_threshold_core_pct'] is not None and b['spike_threshold_core_pct'] is not None
                       and a['spike_threshold_core_pct']==b['spike_threshold_core_pct'])
                       and a['interval_target_ms']==b['interval_target_ms'])
    pairs=[]
    for key in sorted(a['groups'].keys()|b['groups'].keys()):
        old=a['groups'].get(key);new=b['groups'].get(key)
        row=dict(state=key[0],capture_state=key[1],hud_enabled=key[2],globes_configured=key[3],
                 before=old,after=new,average_core_pct_delta=None,spike_share_pp_delta=None)
        if old and new:
            row['average_core_pct_delta']=round(new['average_core_pct']-old['average_core_pct'],3)
            if same_spike_policy and old['spike_known_samples'] and new['spike_known_samples']:
                row['spike_share_pp_delta']=round(100*(new['spike_samples']/new['spike_known_samples']-
                    old['spike_samples']/old['spike_known_samples']),3)
        pairs.append(row)
    return dict(same_logical_cpu_count=type(a['logical_cpus']) is int and a['logical_cpus']>0 and a['logical_cpus']==b['logical_cpus'],
                before={k:v for k,v in a.items() if k!='groups'},
                after={k:v for k,v in b.items() if k!='groups'},
                same_spike_policy=same_spike_policy,groups=pairs,
                note='Retained intervals only; CPU excludes OCR subprocesses. Endpoint states do not prove identical workloads. Deltas are descriptive, not causal savings; missing activity is not zero.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before',help='Standalone resource JSON or full diagnostic ZIP')
    p.add_argument('after',help='Standalone resource JSON or full diagnostic ZIP')
    args=p.parse_args()
    try:result=compare(load_report(args.before),load_report(args.after))
    except (OSError,ValueError,zipfile.BadZipFile,RuntimeError):p.exit(2,'Invalid or unsupported resource report or bundle.\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
