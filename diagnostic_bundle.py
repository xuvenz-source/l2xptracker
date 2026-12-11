"""Combined full diagnostics; no session archive or preference file access."""
import os,tempfile,time,uuid,zipfile
from pathlib import Path
from copy import deepcopy
from datetime import datetime,timezone
from diagnostic_json import write_zip_report
from ocr_evidence import OcrEvidence
from version import BUILD_CHANNEL,VERSION

def prepare_bundle(evidence,monitor,metadata,tahoma,*,now=None,target_evidence=None,_ui_stages=None):
    """Capture a detached export payload on the UI thread, before writing."""
    end=now if now is not None else datetime.now(timezone.utc)
    if end.tzinfo is None:raise ValueError('Bundle time must be timezone-aware')
    end=end.astimezone(timezone.utc)
    timings={key:round(value,3) for key,value in (_ui_stages or {}).items()}
    start=time.perf_counter()
    entries,context=evidence.retained_entries() if evidence is not None else ([],None)
    comparison=evidence.native_comparison_snapshot() if evidence is not None and hasattr(evidence,'native_comparison_snapshot') else None
    timings['chat_snapshot_ms']=round((time.perf_counter()-start)*1000,3)
    start=time.perf_counter()
    resources=monitor.report() if monitor is not None and monitor.count else None
    timings['resource_snapshot_ms']=round((time.perf_counter()-start)*1000,3)
    counts=dict(ocr_rows=len(entries),resource_samples=len(resources['samples']) if resources is not None else 0)
    start=time.perf_counter()
    target=target_evidence.snapshot() if target_evidence is not None else None
    timings['target_snapshot_ms']=round((time.perf_counter()-start)*1000,3)
    if target is not None and target['samples']:counts['target_samples']=len(target['samples'])
    else:target=None
    # Freeze nested recognition metadata before handing it to a worker.
    # Do not duplicate the resource timeline: it lives in its own member.
    start=time.perf_counter()
    tahoma=deepcopy({key:value for key,value in tahoma.items() if key!='resource_monitor'})
    timings['recognition_copy_ms']=round((time.perf_counter()-start)*1000,3)
    tahoma['bundle_preparation']=dict(scope='Wall-clock durations of completed UI snapshot stages for this export; excludes dialogs, worker encoding, disk writes and small assembly overhead. Not exclusive CPU.',stages=timings)
    # Count retained distinct observations, not the duplicated latest-bar
    # views or lifetime miss counters. The payload is already detached.
    vital=tahoma.get('vital_native_misses')
    if isinstance(vital,dict):
        observations=sum(len(rows) for key in ('history','missing_fill_history','success_controls')
                         for rows in vital.get(key,{}).values())
        if observations:counts['vital_observations']=observations
    tahoma['resource_report_file']='l2-resource-diagnostics.json' if resources is not None else None
    scope=dict(kind='full_diagnostic_bundle',channel=BUILD_CHANNEL,created_at=end.isoformat(),counts=counts,
               components=dict(ocr_collection_available=evidence is not None,ocr_rows=bool(entries),latest_chat_crop=context is not None,
                               recognition_report='l2-tahoma-diagnostics.json',resource_report=tahoma['resource_report_file']),
               note='Full aggregate diagnostics and bounded retained OCR evidence. Aggregate counters may span the application lifetime; chat rows cover the current collection only. Nothing reset or uploaded. No session archive or preference files.')
    if 'vital_observations' in counts:scope['components']['vital_observations']='l2-tahoma-diagnostics.json'
    if target is not None:
        scope['components']['target_evidence']='target-evidence.zip'
        scope['note']+=' Target crops are sparse evidence only, not synchronized kill attribution.'
    if comparison is not None:
        counts['native_chat_comparisons']=1
        scope['components']['native_chat_comparison']='native-chat-comparison.json'
    return end,dict(deepcopy(metadata) if evidence is not None else {},bundle=scope),entries,context,tahoma,resources,counts,target,comparison

def write_bundle(directory,prepared):
    """Write only captured data; no UI, live monitor or evidence access."""
    end,metadata,entries,context,tahoma,resources,counts,target_evidence,*extra=prepared
    comparison=extra[0] if extra else None
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    target=directory/f'l2-diagnostic-bundle-{end.strftime("%Y%m%dT%H%M%S%fZ")}-{uuid.uuid4().hex[:12]}.zip'
    fd,name=tempfile.mkstemp(prefix='.diagnostic-bundle-',suffix='.tmp',dir=directory);os.close(fd)
    temp=Path(name)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as archive:
            OcrEvidence.write_entries(archive,metadata,entries,context)
            if comparison is not None:
                from PIL import Image
                from ocr_evidence import png
                previous,current,size,info=comparison
                for name,data in (('previous',previous),('current',current)):
                    archive.writestr('native-chat-'+name+'.png',png(Image.frombytes('RGB',size,data)),compress_type=zipfile.ZIP_STORED)
                write_zip_report(archive,'native-chat-comparison.json',info)
            write_zip_report(archive,'l2-tahoma-diagnostics.json',tahoma)
            if resources is not None:write_zip_report(archive,'l2-resource-diagnostics.json',resources)
            if target_evidence is not None:
                from target_evidence import evidence_zip_bytes
                archive.writestr('target-evidence.zip',evidence_zip_bytes(target_evidence),compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(temp) as archive:
            if archive.testzip() is not None:raise OSError('Diagnostic bundle ZIP failed integrity check.')
        os.replace(temp,target)
        return target,counts
    finally:temp.unlink(missing_ok=True)

def export_bundle(directory,evidence,monitor,metadata,tahoma,*,now=None,target_evidence=None):
    return write_bundle(directory,prepare_bundle(evidence,monitor,metadata,tahoma,now=now,target_evidence=target_evidence))
