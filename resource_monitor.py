"""Opt-in local resource recorder; invoked by the existing UI tick."""
from collections import deque
from copy import deepcopy
from datetime import datetime,timezone
import math,os,time
from diagnostic_json import save_report
from status_telemetry import working_set,gui_resources
from version import VERSION
from performance_stats import VITAL_ACTIVITY

INTERVAL=.5
SPIKE_CPU=30.0
LIMIT=7200
SPIKE_LIMIT=128
DELAY_LIMIT=64
RAM_JUMP_LIMIT=64
RAM_JUMP_BYTES=16*1024**2
STATES=('tracking','paused','idle','draining','mixed','unknown')
# Completed timers, not successful recognition or subprocess CPU.
OCR_ACTIVITY=('chat_ocr_call','vital_ocr_call','vital_ocr','player_status_worker')
GUI_RESOURCE_COLUMNS=('gdi_objects','user_objects')

def comparable_context(context,state):
    capture=context.get('capture_state')
    hud=context.get('hud_enabled');globes=context.get('globes_configured')
    if state not in ('tracking','paused','idle','draining') or type(hud) is not bool or type(globes) is not bool:return None
    if state in ('idle','draining') and capture is None:capture='NOT RUNNING'
    if capture not in ('WAITING FOR CHAT','CHAT HIDDEN','CHAT READY','SYNCING CHAT','SESSION ACTIVE','NOT RUNNING'):return None
    return state,capture,hud,globes

def operation_delta(totals,prior,name):
    current=totals.get(name,(0.,0))[1];previous=prior.get(name,(0.,0))[1]
    return current-previous if current>=previous else None

_IMMUTABLE_JSON_TYPES=(str,int,float,bool,type(None))

def detach_resource_data(root):
    """Detach normal JSON resource data with fewer scalar deepcopy calls.

    Preserve aliases and cycles within the copy, and use ordinary deepcopy
    for unusual caller-supplied objects. Never share mutable containers
    with a published recorder row or the live monitor.
    """
    memo={}
    def clone(value):
        kind=type(value)
        if kind in _IMMUTABLE_JSON_TYPES:return value
        key=id(value)
        if key in memo:return memo[key]
        if kind is dict and all(type(k) is str for k in value):
            result=value.copy();memo[key]=result
            for k,item in value.items():
                if type(item) not in _IMMUTABLE_JSON_TYPES:result[k]=clone(item)
            return result
        if kind is list:
            result=value.copy();memo[key]=result
            for i,item in enumerate(value):
                if type(item) not in _IMMUTABLE_JSON_TYPES:result[i]=clone(item)
            return result
        return deepcopy(value,memo)
    return clone(root)

def detached_records(rows):
    """Detach a published timeline, retaining internal aliases."""
    return detach_resource_data(list(rows))


class MemoryEndpoints:
    """Constant-space working-set summary; never infer missing readings."""
    def __init__(self):
        self.valid=0;self.missing=0
        self.first=None;self.last=None;self.minimum=None;self.maximum=None
        self.first_at=None;self.last_at=None
    def observe(self,ram,stamp):
        if type(ram) is not int or ram<0:
            self.missing+=1;return
        if not self.valid:
            self.first=self.minimum=self.maximum=ram;self.first_at=stamp
        else:
            self.minimum=min(self.minimum,ram);self.maximum=max(self.maximum,ram)
        self.valid+=1;self.last=ram;self.last_at=stamp
    def report(self):
        return dict(valid_readings=self.valid,missing_readings=self.missing,
                    first_bytes=self.first,last_bytes=self.last,min_bytes=self.minimum,max_bytes=self.maximum,
                    first_valid_at=self.first_at,last_valid_at=self.last_at,
                    net_change_bytes=self.last-self.first if self.valid>=2 else None,
                    scope='Working-set endpoint observations in recording order; missing samples excluded. Net change can span gaps and is not an allocation rate or evidence of a memory leak.')


class GuiResourceEndpoints:
    """Fixed-size observed handle counts; absence is not a zero count."""
    def __init__(self):
        self.columns={k:MemoryEndpoints() for k in GUI_RESOURCE_COLUMNS}
    def observe(self,values,stamp):
        if not isinstance(values,(tuple,list)) or len(values)!=len(GUI_RESOURCE_COLUMNS):
            values=(None,)*len(GUI_RESOURCE_COLUMNS)
        clean=[v if type(v) is int and v>=0 else None for v in values]
        for name,v in zip(GUI_RESOURCE_COLUMNS,clean):
            self.columns[name].observe(v,stamp)
        return clean
    def report(self):
        result={}
        for name,endpoints in self.columns.items():
            result[name]=dict(valid_readings=endpoints.valid,missing_readings=endpoints.missing,
                first_count=endpoints.first,last_count=endpoints.last,min_count=endpoints.minimum,
                max_count=endpoints.maximum,first_valid_at=endpoints.first_at,last_valid_at=endpoints.last_at,
                net_change_count=endpoints.last-endpoints.first if endpoints.valid>=2 else None)
        return dict(scope='Observed current-process GDI/USER object counts, not bytes or proof of a resource leak. Missing readings excluded.',**result)


class ResourceMonitor:
    def __init__(self,enabled=False):
        self.enabled=bool(enabled)
        self.logical_cpus=os.cpu_count() or 1
        self.reset()

    def reset(self):
        self.samples=deque(maxlen=LIMIT)
        self.spikes=deque(maxlen=SPIKE_LIMIT)
        self.delays=deque(maxlen=DELAY_LIMIT);self.ram_jumps=deque(maxlen=RAM_JUMP_LIMIT)
        self.previous=None;self.previous_ram=None;self.peak=None;self.peak_ram=None
        self.longest_sample=None;self.peak_ram_sample=None;self.ram_jump_count=0
        self.count=0;self.spike_count=0;self.total_cpu=0.;self.total_wall=0.;self._peak_cpu=-1.
        self.started=None
        self.memory_endpoints=MemoryEndpoints()
        self.gui_endpoints=GuiResourceEndpoints()
        self.state_totals={}
        self.delayed_samples=0;self.longest_interval=0.

    def enable(self,value):
        if bool(value)!=self.enabled:
            self.enabled=bool(value);self.previous=None;self.previous_ram=None

    def due(self,wall):
        """Allow callers to skip building context on non-sampling UI ticks."""
        return self.enabled and (self.previous is None or not 0<=wall-self.previous[0]<INTERVAL)

    def poll(self,stats,context,wall=None,cpu=None,memory=working_set,stamp=None,gui=gui_resources):
        if not self.enabled:return None
        wall=time.monotonic() if wall is None else wall
        if not self.due(wall):return None
        prior=self.previous
        state=context.get('state','unknown')
        if state not in STATES:state='unknown'
        cpu=time.process_time() if cpu is None else cpu
        # A bad clock endpoint breaks the interval, rather than producing
        # non-finite diagnostics or attributing work across an unknown gap.
        if not math.isfinite(wall) or not math.isfinite(cpu) or cpu<0:
            self.previous=None;self.previous_ram=None
            return None
        totals,vital=stats.cpu_snapshot(sparse=True,include_vital=True)
        endpoint=comparable_context(context,state)
        self.previous=(wall,cpu,totals,state,vital,endpoint)
        if prior is None or wall<=prior[0] or cpu<prior[1]:
            self.previous_ram=None
            return None
        elapsed=wall-prior[0];used=cpu-prior[1]
        percent=100*used/elapsed
        if not math.isfinite(elapsed) or not math.isfinite(percent):
            self.previous_ram=None
            return None
        timestamp=stamp or datetime.now(timezone.utc).isoformat(timespec='milliseconds')
        try:ram=memory()
        except (OSError,AttributeError):ram=None
        if type(ram) is not int or ram<0:ram=None
        self.memory_endpoints.observe(ram,timestamp)
        try:handles=gui()
        except (OSError,AttributeError):handles=None
        handles=self.gui_endpoints.observe(handles,timestamp)
        ram_delta=ram-self.previous_ram if ram is not None and self.previous_ram is not None else None
        self.previous_ram=ram
        bucket=state if state==prior[3] else 'mixed'
        # Preserve the actual interval classification for bounded snapshots.
        # The endpoint alone cannot establish whether a pause/resume occurred.
        # Classify once using the unrounded measurements. Recent exports
        # can distinguish a genuine threshold crossing from rounded values.
        delayed=elapsed>2*INTERVAL
        spike=percent>=SPIKE_CPU
        ram_jump=ram_delta>=RAM_JUMP_BYTES if ram_delta is not None else None
        prior_context=prior[5]
        context_stable=None if endpoint is None or prior_context is None else endpoint==prior_context
        row=dict(context,context_stable=context_stable,at=timestamp,interval_ms=round(elapsed*1000,1),cpu_core_pct=round(percent,2),
                 cpu_total_pct=round(percent/self.logical_cpus,2),ram_bytes=ram,state=state,interval_state=bucket,
                 cpu_spike=spike,sampling_delayed=delayed,ram_jump=ram_jump,
                 gui_objects=handles,
                 ocr_completed=[operation_delta(totals,prior[2],name) for name in OCR_ACTIVITY],
                 vital_activity=[n-old if n>=old else None for n,old in zip(vital,prior[4])])
        self.samples.append(row);self.count+=1;self.total_cpu+=used;self.total_wall+=elapsed
        longest=elapsed>self.longest_interval
        if delayed:self.delayed_samples+=1
        self.longest_interval=max(self.longest_interval,elapsed)
        summary=self.state_totals.get(bucket)
        if summary is None:
            summary=self.state_totals[bucket]=dict(samples=0,wall=0.,cpu=0.,peak_cpu=0.,peak_ram=None,spikes=0)
        summary['samples']+=1;summary['wall']+=elapsed;summary['cpu']+=used
        summary['peak_cpu']=max(summary['peak_cpu'],percent)
        if ram is not None:summary['peak_ram']=max(summary['peak_ram'] or 0,ram)
        if spike:summary['spikes']+=1
        if self.started is None:self.started=timestamp
        ram_peak=ram is not None and (self.peak_ram is None or ram>self.peak_ram)
        if ram_peak:self.peak_ram=ram
        is_peak=percent>self._peak_cpu
        if spike or is_peak or delayed or longest or ram_peak or ram_jump:
            # Timers are cumulative and can overlap or finish across a sample
            # boundary. These deltas are leads, not exclusive attribution.
            work=[]
            for name,(seconds,calls) in totals.items():
                before,old_calls=prior[2].get(name,(0.,0))
                if seconds>before:
                    work.append(dict(operation=name,cpu_ms=round((seconds-before)*1000,3),calls=max(0,calls-old_calls)))
            work.sort(key=lambda item:item['cpu_ms'],reverse=True)
            detail=dict(row,top_operations=work[:5])
            if longest:self.longest_sample=detail
            if delayed:self.delays.append(detail)
            if ram_peak:self.peak_ram_sample=detail
            if ram_jump:
                self.ram_jumps.append(dict(detail,ram_delta_bytes=ram_delta));self.ram_jump_count+=1
            if is_peak:self.peak=detail;self._peak_cpu=percent
            if spike:
                self.spikes.append(detail);self.spike_count+=1
        return row

    def _report_view(self):
        """UI-thread-only report assembly; rows remain recorder-owned."""
        by_state={name:dict(samples=v['samples'],observed_seconds=round(v['wall'],3),
                            average_cpu_core_pct=round(100*v['cpu']/v['wall'],2),
                            peak_cpu_core_pct=round(v['peak_cpu'],2),peak_ram_bytes=v['peak_ram'],
                            spikes=v['spikes']) for name,v in self.state_totals.items()}
        report=dict(schema=1,version=VERSION,enabled=self.enabled,logical_cpus=self.logical_cpus,
                    scope='Tracker process only; excludes OCR subprocesses. CPU is averaged over actual sample interval. UI stalls can delay sampling. Operation deltas overlap and include work completed across interval boundaries.',
                    interval_target_ms=500,spike_threshold_core_pct=SPIKE_CPU,started=self.started,
                    ocr_activity_columns=list(OCR_ACTIVITY),ocr_activity_scope='Completed timer counts since the preceding valid sample; may include failed calls and overlapping work. Not subprocess CPU. Null means counters decreased.',
                    vital_activity_columns=list(VITAL_ACTIVITY),vital_activity_scope='Fallback decisions and avoided alternate calls between valid sampled endpoints; null means a decreased counter. No image or text retained.',
                    gui_resource_columns=list(GUI_RESOURCE_COLUMNS),gui_resource_summary=self.gui_endpoints.report(),
                    samples_total=self.count,retained_samples=len(self.samples),
                    dropped_old_samples=self.count-len(self.samples),spikes_total=self.spike_count,
                    average_cpu_core_pct=round(100*self.total_cpu/self.total_wall,2) if self.total_wall else None,
                    observed_seconds=round(self.total_wall,3),
                    delayed_samples=self.delayed_samples,longest_interval_ms=round(self.longest_interval*1000,1),
                    longest_interval_sample=self.longest_sample,recent_delays=list(self.delays),
                    ram_jump_threshold_bytes=RAM_JUMP_BYTES,ram_jumps_total=self.ram_jump_count,
                    recent_ram_jumps=list(self.ram_jumps),peak_ram_sample=self.peak_ram_sample,
                    working_set_summary=self.memory_endpoints.report(),
                    memory_event_scope='Working-set endpoints only. Growth between consecutive valid samples is not allocation size or proof of a leak. Unknown readings and recording gaps break comparison. Sampling delays are not proof of UI freezes.',
                    state_summary=by_state,state_summary_scope='Lifetime intervals classified by endpoint state; changed endpoints are mixed. Changes between samples may be missed. Not exact session durations.',
                    context_stable_scope='True means matching state, capture status, HUD and globe configuration at both observed endpoints. False means a known change; null means an unavailable endpoint. Intermediate changes may be missed.',
                    peak=self.peak,peak_ram_bytes=self.peak_ram,
                    recent_spikes=list(self.spikes),samples=list(self.samples))
        return report

    def report(self):
        """Detached snapshot for callers and diagnostic worker threads."""
        return detach_resource_data(self._report_view())

    def save(self,path):
        """Synchronous UI-thread checkpoint; no detached timeline needed.

        The recorder is UI-owned and the atomic JSON writer only reads the
        report while this call is active. Manual worker exports must still
        use report() to capture detached data before starting the worker.
        """
        save_report(self._report_view(),path)
