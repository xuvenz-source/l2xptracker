"""Non-destructive, bounded recent diagnostic bundle."""
import json,os,tempfile,uuid,zipfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
from ocr_evidence import OcrEvidence
from version import VERSION,BUILD_CHANNEL

WINDOWS=(5,15,30)

class NoRecentEvidence(ValueError):pass

def in_window(value,start,end):
    try:
        stamp=datetime.fromisoformat(value)
        return stamp.tzinfo is not None and start<=stamp<=end
    except (ValueError,TypeError,OverflowError):
        return False

def recent_resources(monitor,start,end):
    if monitor is None:return None
    # Resource polling and export both run on the UI thread. Copy only the
    # retained records in the selected window, never the lifetime summary.
    def rows(source):
        return [row for row in source if in_window(row.get('at'),start,end)]
    samples=rows(monitor.samples)
    spikes=rows(monitor.spikes);delays=rows(monitor.delays);jumps=rows(monitor.ram_jumps)
    if not (samples or spikes or delays or jumps):return None
    return dict(schema=1,version=VERSION,scope='Retained resource records with interval endpoints inside the snapshot window; intervals may begin earlier. Tracker process only; OCR subprocesses excluded. Operation timings may overlap.',
                window_start=start.isoformat(),window_end=end.isoformat(),logical_cpus=monitor.logical_cpus,
                recording_enabled=monitor.enabled,interval_target_ms=500,
                samples=samples,recent_spikes=spikes,recent_delays=delays,recent_ram_jumps=jumps,
                retained_samples=len(samples))

def export_snapshot(directory,minutes,evidence,monitor,metadata,*,now=None):
    if type(minutes) is not int or minutes not in WINDOWS:raise ValueError('Invalid evidence snapshot window')
    end=now if now is not None else datetime.now(timezone.utc)
    if end.tzinfo is None:raise ValueError('Snapshot time must be timezone-aware')
    end=end.astimezone(timezone.utc);start=end-timedelta(minutes=minutes)
    entries=[]
    if evidence is not None:
        retained,_=evidence.retained_entries()
        entries=[sample for sample in retained if in_window(sample[2].get('recorded_at'),start,end)]
        entries.sort(key=lambda sample:sample[2]['recorded_at'])
    resources=recent_resources(monitor,start,end)
    if not entries and resources is None:
        raise NoRecentEvidence('No retained evidence in the selected window. Try a longer window or enable OCR collection before starting a session and resource recording before testing.')
    counts=dict(ocr_rows=len(entries),resource_samples=len(resources['samples']) if resources else 0)
    scope=dict(kind='recent_evidence_snapshot',channel=BUILD_CHANNEL,window_minutes=minutes,window_start=start.isoformat(),window_end=end.isoformat(),counts=counts,
               note='Bounded retained evidence only, not complete session history. OCR timestamps are recording times. No full chat frame or lifetime counters. Resource intervals selected by end timestamp. Full exports remain available.')
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    target=directory/f'l2-evidence-snapshot-{end.strftime("%Y%m%dT%H%M%S%fZ")}-{uuid.uuid4().hex[:12]}.zip'
    fd,name=tempfile.mkstemp(prefix='.evidence-snapshot-',suffix='.tmp',dir=directory);os.close(fd)
    temp=Path(name)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            OcrEvidence.write_entries(archive,dict(metadata if entries else {},snapshot=scope),entries)
            if resources is not None:
                archive.writestr('l2-resource-diagnostics.json',json.dumps(resources,indent=2,ensure_ascii=False))
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:raise OSError('Evidence snapshot ZIP failed integrity check.')
        os.replace(temp,target)
        return target,counts
    finally:temp.unlink(missing_ok=True)
