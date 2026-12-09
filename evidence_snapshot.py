"""Non-destructive, bounded recent diagnostic bundle."""
import math,os,tempfile,uuid,zipfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
from copy import deepcopy
from ocr_evidence import OcrEvidence
from diagnostic_json import write_zip_report
from resource_monitor import INTERVAL,SPIKE_CPU,STATES,OCR_ACTIVITY,MemoryEndpoints,VITAL_ACTIVITY,GuiResourceEndpoints,GUI_RESOURCE_COLUMNS,detach_resource_data
from version import VERSION,BUILD_CHANNEL

WINDOWS=(5,15,30)

class NoRecentEvidence(ValueError):pass

def in_window(value,start,end):
    try:
        stamp=datetime.fromisoformat(value)
        return stamp.tzinfo is not None and start<=stamp<=end
    except (ValueError,TypeError,OverflowError):
        return False

def summarize_samples(samples):
    """Weighted CPU estimates from retained interval endpoints only."""
    states={};interval_states={}
    total_wall=total_cpu=0.
    peak_cpu=peak_ram=None
    memory_endpoints=MemoryEndpoints()
    gui_endpoints=GuiResourceEndpoints()
    longest_ms=None;delayed=spikes=0
    exact_spikes=exact_delays=exact_jumps=0;spike_classified=delay_classified=jump_classified=0;valid_intervals=0
    ocr_totals=dict.fromkeys(OCR_ACTIVITY,0);ocr_coverage=dict.fromkeys(OCR_ACTIVITY,0)
    vital_totals=dict.fromkeys(VITAL_ACTIVITY,0);vital_coverage=dict.fromkeys(VITAL_ACTIVITY,0)
    for row in samples:
        ms=row.get('interval_ms');cpu=row.get('cpu_core_pct');ram=row.get('ram_bytes')
        if type(ms) not in (int,float) or type(cpu) not in (int,float) or not math.isfinite(ms) or not math.isfinite(cpu) or ms<=0 or cpu<0:continue
        valid_intervals+=1
        memory_endpoints.observe(ram,row.get('at'))
        gui_endpoints.observe(row.get('gui_objects'),row.get('at'))
        # Use only explicit boolean flags from the recorder. Older rows
        # or malformed flags cannot establish an exact threshold crossing.
        spike=row.get('cpu_spike');delay=row.get('sampling_delayed');jump=row.get('ram_jump')
        if type(spike) is bool:
            spike_classified+=1;exact_spikes+=spike
        if type(delay) is bool:
            delay_classified+=1;exact_delays+=delay
        if type(jump) is bool:
            jump_classified+=1;exact_jumps+=jump
        activity=row.get('ocr_completed')
        if isinstance(activity,(tuple,list)) and len(activity)==len(OCR_ACTIVITY):
            for name,count in zip(OCR_ACTIVITY,activity):
                if type(count) is int and count>=0:
                    ocr_totals[name]+=count;ocr_coverage[name]+=1
        vital=row.get('vital_activity')
        if isinstance(vital,(tuple,list)) and len(vital)==len(VITAL_ACTIVITY):
            for name,count in zip(VITAL_ACTIVITY,vital):
                if type(count) is int and count>=0:
                    vital_totals[name]+=count;vital_coverage[name]+=1
        seconds=ms/1000
        longest_ms=ms if longest_ms is None else max(longest_ms,ms)
        delayed+=ms>2*INTERVAL*1000
        spikes+=cpu>=SPIKE_CPU
        total_wall+=seconds;total_cpu+=seconds*cpu/100
        peak_cpu=cpu if peak_cpu is None else max(peak_cpu,cpu)
        if type(ram) is int and ram>=0:peak_ram=ram if peak_ram is None else max(peak_ram,ram)
        state=row.get('state','unknown')
        if state not in STATES:state='unknown'
        # Old rows without a captured interval classification are unknown,
        # never reconstructed from adjacent retained endpoint samples.
        interval_state=row.get('interval_state','unknown')
        if interval_state not in STATES:interval_state='unknown'
        for groups,key in ((states,state),(interval_states,interval_state)):
            group=groups.setdefault(key,[0,0.,0.])
            group[0]+=1;group[1]+=seconds;group[2]+=seconds*cpu/100
    def state_summary(groups):
        return {state:dict(samples=n,observed_interval_seconds=round(wall,3),
                    average_cpu_core_pct=round(100*cpu/wall,2)) for state,(n,wall,cpu) in groups.items()}
    return dict(observed_interval_seconds=round(total_wall,3),
                average_cpu_core_pct=round(100*total_cpu/total_wall,2) if total_wall else None,
                peak_cpu_core_pct=peak_cpu,peak_ram_bytes=peak_ram,
                working_set_summary=memory_endpoints.report(),gui_resource_summary=gui_endpoints.report(),
                longest_interval_ms=longest_ms,rounded_delayed_intervals=delayed,rounded_spike_intervals=spikes,
                exact_threshold_counts=dict(cpu_spikes=exact_spikes,sampling_delays=exact_delays,ram_jumps=exact_jumps,
                    spike_classified_intervals=spike_classified,delay_classified_intervals=delay_classified,ram_jump_classified_intervals=jump_classified,
                    valid_intervals=valid_intervals,
                    scope='Unrounded recorder classifications among valid retained intervals. Missing flags and unknown RAM comparisons are excluded, not inferred. Compare classified interval counts with valid intervals for coverage.'),
                ocr_activity=dict(completed=ocr_totals,classified_intervals=ocr_coverage,
                    scope='Completed timer counts among retained valid intervals; missing or decreased counter data excluded. Includes failures; timers can overlap. Not subprocess CPU.'),
                vital_activity=dict(completed=vital_totals,classified_intervals=vital_coverage,
                    scope='Fallback decisions and avoided alternate calls among retained valid intervals; missing or decreased counters excluded. Not all vital capture attempts.'),
                by_endpoint_state=state_summary(states),by_interval_state=state_summary(interval_states),
                interval_state_scope='Recorded start/end state classification; changed endpoints are mixed. Missing classifications are unknown. Intermediate changes may be missed.',
                scope='Weighted estimates and threshold counts from rounded retained samples only; threshold-edge counts may differ from full recorder totals. State is the interval endpoint, not exact session duration. Intervals may start before the selected window; gaps and evicted samples are not reconstructed.')

def recent_resources(monitor,start,end,*,summarize=True):
    if monitor is None:return None
    # Resource polling and export both run on the UI thread. Copy only the
    # retained records in the selected window, never the lifetime summary.
    def rows(source):
        return [row for row in source if in_window(row.get('at'),start,end)]
    # One memo for all selected records: detail rows can share nested
    # counters with ordinary samples. Keep aliases inside the detached
    # payload, but never share mutable data with the recorder.
    samples,spikes,delays,jumps=detach_resource_data([
        rows(monitor.samples),rows(monitor.spikes),rows(monitor.delays),rows(monitor.ram_jumps)])
    if not (samples or spikes or delays or jumps):return None
    report=dict(schema=1,version=VERSION,scope='Retained resource records with interval endpoints inside the snapshot window; intervals may begin earlier. Tracker process only; OCR subprocesses excluded. Operation timings may overlap.',
                window_start=start.isoformat(),window_end=end.isoformat(),logical_cpus=monitor.logical_cpus,
                recording_enabled=monitor.enabled,interval_target_ms=round(INTERVAL*1000),spike_threshold_core_pct=SPIKE_CPU,ocr_activity_columns=list(OCR_ACTIVITY),
                vital_activity_columns=list(VITAL_ACTIVITY),gui_resource_columns=list(GUI_RESOURCE_COLUMNS),samples=samples,recent_spikes=spikes,recent_delays=delays,recent_ram_jumps=jumps,
                retained_samples=len(samples),
                retained_event_counts=dict(spikes=len(spikes),delays=len(delays),ram_jumps=len(jumps)))
    if summarize:report['window_summary']=summarize_samples(samples)
    return report

def recent_vitals(vital,start,end):
    """Select recorded observations, not latest values or lifetime counters."""
    if vital is None:return None
    report=vital.native_observation_history(predicate=lambda row:in_window(
        row.get('last_observed_at',row.get('recorded_at')),start,end))
    selected={}
    for source,target in (('history','native_misses'),('missing_fill_history','missing_fill'),('success_controls','success_controls')):
        bars=report.get(source,{})
        if bars:selected[target]=bars
    if not selected:return None
    count=sum(len(rows) for bars in selected.values() for rows in bars.values())
    return dict(schema=1,version=VERSION,window_start=start.isoformat(),
                window_end=end.isoformat(),retained_observations=count,
                scope='Only retained opted-in HP/MP masks recorded or actually re-observed within this window. Exact repeat timestamps are rate-limited; unchanged captures may be absent; successful controls are production-compatible, not independent ground truth. No player names or full screenshots.',
                **selected)


def prepare_snapshot(minutes,evidence,monitor,metadata,*,now=None,vital=None,target_evidence=None):
    """Capture the selected time window on the UI thread."""
    if type(minutes) is not int or minutes not in WINDOWS:raise ValueError('Invalid evidence snapshot window')
    end=now if now is not None else datetime.now(timezone.utc)
    if end.tzinfo is None:raise ValueError('Snapshot time must be timezone-aware')
    end=end.astimezone(timezone.utc);start=end-timedelta(minutes=minutes)
    entries=[]
    if evidence is not None:
        entries,_=evidence.retained_entries(
            predicate=lambda sample:in_window(sample[2].get('recorded_at'),start,end),
            include_context=False)
        entries.sort(key=lambda sample:datetime.fromisoformat(sample[2]['recorded_at']))
    resources=recent_resources(monitor,start,end,summarize=False)
    vitals=recent_vitals(vital,start,end)
    target=target_evidence.snapshot(predicate=lambda recorded:in_window(recorded,start,end)) if target_evidence is not None else None
    if target is not None and not target['samples']:target=None
    if not entries and resources is None and vitals is None and target is None:
        raise NoRecentEvidence('No retained evidence in the selected window. Try a longer window or enable diagnostic collection before starting a session.')
    counts=dict(ocr_rows=len(entries),resource_samples=len(resources['samples']) if resources else 0)
    if vitals is not None:counts['vital_observations']=vitals['retained_observations']
    if target is not None:counts['target_samples']=len(target['samples'])
    scope=dict(kind='recent_evidence_snapshot',channel=BUILD_CHANNEL,window_minutes=minutes,window_start=start.isoformat(),window_end=end.isoformat(),counts=counts,
               note='Bounded retained evidence only, not complete session history. OCR timestamps are recording times. No full chat frame or lifetime counters. Resource intervals selected by end timestamp; HP/MP masks selected by most recent recording or exact repeat observation timestamp if retained. Full exports remain available.')
    if target is not None:
        scope['note']+=' Target crops selected by UTC retention time; target manifest dropped count covers the original collection.'
    prepared=(end,dict(deepcopy(metadata) if entries else {},snapshot=scope),entries,resources,counts)
    if target is not None:return (*prepared,vitals,target)
    return prepared if vitals is None else (*prepared,vitals)

def write_snapshot(directory,prepared):
    """Encode and verify only captured evidence and resource records."""
    end,metadata,entries,resources,counts,*extra=prepared
    vitals=extra[0] if extra else None
    target_evidence=extra[1] if len(extra)>1 else None
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    target=directory/f'l2-evidence-snapshot-{end.strftime("%Y%m%dT%H%M%S%fZ")}-{uuid.uuid4().hex[:12]}.zip'
    fd,name=tempfile.mkstemp(prefix='.evidence-snapshot-',suffix='.tmp',dir=directory);os.close(fd)
    temp=Path(name)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            OcrEvidence.write_entries(archive,metadata,entries)
            if resources is not None:
                # Compute window statistics from the detached samples on
                # the writer thread. Do not mutate the prepared payload.
                report=dict(resources,window_summary=summarize_samples(resources['samples']))
                write_zip_report(archive,'l2-resource-diagnostics.json',report)
            if vitals is not None:
                write_zip_report(archive,'l2-vital-evidence.json',vitals)
            if target_evidence is not None:
                from target_evidence import evidence_zip_bytes
                archive.writestr('target-evidence.zip',evidence_zip_bytes(target_evidence),compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:raise OSError('Evidence snapshot ZIP failed integrity check.')
        os.replace(temp,target)
        return target,counts
    finally:temp.unlink(missing_ok=True)

def export_snapshot(directory,minutes,evidence,monitor,metadata,*,now=None,vital=None,target_evidence=None):
    return write_snapshot(directory,prepare_snapshot(minutes,evidence,monitor,metadata,now=now,vital=vital,target_evidence=target_evidence))
