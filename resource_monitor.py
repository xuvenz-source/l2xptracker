"""Opt-in local resource recorder; invoked by the existing UI tick."""
from collections import deque
from datetime import datetime,timezone
import json,math,os,tempfile,time
from pathlib import Path
from status_telemetry import working_set
from version import VERSION

INTERVAL=.5
SPIKE_CPU=30.0
LIMIT=7200
SPIKE_LIMIT=128
STATES=('tracking','paused','idle','draining','mixed','unknown')

class ResourceMonitor:
    def __init__(self,enabled=False):
        self.enabled=bool(enabled)
        self.logical_cpus=os.cpu_count() or 1
        self.reset()

    def reset(self):
        self.samples=deque(maxlen=LIMIT)
        self.spikes=deque(maxlen=SPIKE_LIMIT)
        self.previous=None;self.peak=None;self.peak_ram=None
        self.count=0;self.spike_count=0;self.total_cpu=0.;self.total_wall=0.;self._peak_cpu=-1.
        self.started=None
        self.state_totals={}
        self.delayed_samples=0;self.longest_interval=0.

    def enable(self,value):
        if bool(value)!=self.enabled:
            self.enabled=bool(value);self.previous=None

    def due(self,wall):
        """Allow callers to skip building context on non-sampling UI ticks."""
        return self.enabled and (self.previous is None or not 0<=wall-self.previous[0]<INTERVAL)

    def poll(self,stats,context,wall=None,cpu=None,memory=working_set,stamp=None):
        if not self.enabled:return None
        wall=time.monotonic() if wall is None else wall
        if not self.due(wall):return None
        prior=self.previous
        state=context.get('state','unknown')
        if state not in STATES:state='unknown'
        cpu=time.process_time() if cpu is None else cpu
        totals=stats.cpu_snapshot()
        self.previous=(wall,cpu,totals,state)
        if prior is None or wall<=prior[0] or cpu<prior[1]:return None
        elapsed=wall-prior[0];used=cpu-prior[1]
        percent=100*used/elapsed
        if not math.isfinite(percent):return None
        timestamp=stamp or datetime.now(timezone.utc).isoformat(timespec='milliseconds')
        ram=memory()
        row=dict(at=timestamp,interval_ms=round(elapsed*1000,1),cpu_core_pct=round(percent,2),
                 cpu_total_pct=round(percent/self.logical_cpus,2),ram_bytes=ram,**context)
        self.samples.append(row);self.count+=1;self.total_cpu+=used;self.total_wall+=elapsed
        if elapsed>2*INTERVAL:self.delayed_samples+=1
        self.longest_interval=max(self.longest_interval,elapsed)
        bucket=state if state==prior[3] else 'mixed'
        summary=self.state_totals.setdefault(bucket,dict(samples=0,wall=0.,cpu=0.,peak_cpu=0.,peak_ram=None,spikes=0))
        summary['samples']+=1;summary['wall']+=elapsed;summary['cpu']+=used
        summary['peak_cpu']=max(summary['peak_cpu'],percent)
        if ram is not None:summary['peak_ram']=max(summary['peak_ram'] or 0,ram)
        if percent>=SPIKE_CPU:summary['spikes']+=1
        if self.started is None:self.started=timestamp
        if ram is not None:self.peak_ram=max(self.peak_ram or 0,ram)
        is_peak=percent>self._peak_cpu
        if percent>=SPIKE_CPU or is_peak:
            # Timers are cumulative and can overlap or finish across a sample
            # boundary. These deltas are leads, not exclusive attribution.
            work=[]
            for name,(seconds,calls) in totals.items():
                before,old_calls=prior[2].get(name,(0.,0))
                if seconds>before:
                    work.append(dict(operation=name,cpu_ms=round((seconds-before)*1000,3),calls=max(0,calls-old_calls)))
            work.sort(key=lambda item:item['cpu_ms'],reverse=True)
            detail=dict(row,top_operations=work[:5])
            if is_peak:self.peak=detail;self._peak_cpu=percent
            if percent>=SPIKE_CPU:
                self.spikes.append(detail);self.spike_count+=1
        return row

    def report(self):
        by_state={name:dict(samples=v['samples'],observed_seconds=round(v['wall'],3),
                            average_cpu_core_pct=round(100*v['cpu']/v['wall'],2),
                            peak_cpu_core_pct=round(v['peak_cpu'],2),peak_ram_bytes=v['peak_ram'],
                            spikes=v['spikes']) for name,v in self.state_totals.items()}
        return dict(schema=1,version=VERSION,enabled=self.enabled,logical_cpus=self.logical_cpus,
                    scope='Tracker process only; excludes OCR subprocesses. CPU is averaged over actual sample interval. UI stalls can delay sampling. Operation deltas overlap and include work completed across interval boundaries.',
                    interval_target_ms=500,spike_threshold_core_pct=SPIKE_CPU,started=self.started,
                    samples_total=self.count,retained_samples=len(self.samples),
                    dropped_old_samples=self.count-len(self.samples),spikes_total=self.spike_count,
                    average_cpu_core_pct=round(100*self.total_cpu/self.total_wall,2) if self.total_wall else None,
                    delayed_samples=self.delayed_samples,longest_interval_ms=round(self.longest_interval*1000,1),
                    state_summary=by_state,state_summary_scope='Lifetime intervals classified by endpoint state; changed endpoints are mixed. Changes between samples may be missed. Not exact session durations.',
                    peak=self.peak,peak_ram_bytes=self.peak_ram,
                    recent_spikes=list(self.spikes),samples=list(self.samples))

    def save(self,path):
        """Atomic replace: one latest report, no unbounded file accumulation."""
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        fd,name=tempfile.mkstemp(prefix='.resources-',suffix='.tmp',dir=path.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as out:
                json.dump(self.report(),out,separators=(',',':'),allow_nan=False)
            os.replace(name,path)
        finally:
            Path(name).unlink(missing_ok=True)
