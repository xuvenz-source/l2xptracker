"""Compact status strip; telemetry refresh is independent of capture."""
import time, tkinter as tk
from tkinter import ttk
from status_telemetry import ProcessSampler,working_set,telemetry_values
from performance_stats import performance

class StatusStrip(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,style='Telemetry.TFrame',padding=(10,3))
        self.app=app;self.sampler=ProcessSampler();self.next_sample=0
        self.labels=[]
        ttk.Label(self,text='TRACKER PROCESS',style='Telemetry.Caption.TLabel').pack(side='left',padx=(0,12))
        for text in telemetry_values(None,None,None,None):
            label=ttk.Label(self,text=text,style='Telemetry.TLabel');label.pack(side='left',padx=(0,13));self.labels.append(label)
        ttk.Label(self,text='CPU / RAM exclude OCR subprocesses',style='Telemetry.Caption.TLabel').pack(side='right')
    def refresh(self,now=None):
        now=time.monotonic() if now is None else now
        monitor=getattr(self.app,'resource_monitor',None)
        recorded=None
        if monitor is not None and monitor.due(now):
            cfg=getattr(self.app,'hud_config',{})
            gate=getattr(self.app,'pause_gate',None)
            running=self.app.running
            pending=self.app.pending
            queue=getattr(self.app,'jobs',None)
            hud_choice=getattr(self.app,'hud_enabled',None)
            capture=getattr(self.app,'capture_state',None)
            if capture not in ('WAITING FOR CHAT','CHAT HIDDEN','CHAT READY','SYNCING CHAT','SESSION ACTIVE'):capture=None
            paused=running and gate is not None and gate.snapshot()[0]
            context=dict(capture_state=capture if running else None,state='paused' if paused else
                         'tracking' if running else 'draining' if pending else 'idle',
                         hud_enabled=bool(hud_choice.get()) if hud_choice is not None else bool(cfg.get('visible',False)),
                         globes_configured=bool(cfg.get('show_vitals',False) and cfg.get('vital_style')=='Globes'),
                         queue_batches=queue.qsize() if queue is not None and (running or pending) else 0)
            recorded=monitor.poll(performance,context,wall=now,memory=working_set)
        if now<self.next_sample:return
        self.next_sample=now+2
        # A coincident recorder sample already measured queue depth and RAM
        # on this UI tick. Reuse both so the display describes that same sample.
        # Without a valid current sample, obtain fresh values as before.
        if recorded is not None:
            depth=recorded['queue_batches']
        else:
            queue=getattr(self.app,'jobs',None)
            depth=queue.qsize() if queue is not None and (self.app.running or self.app.pending) else 0
        stats=performance.operation('chat_ocr_call')
        values=telemetry_values(self.sampler.sample(wall=now),recorded['ram_bytes'] if recorded is not None else working_set(),depth,stats['p50_ms'])
        if monitor is not None and monitor.enabled:
            summary=getattr(self.app,'resource_summary',None)
            if summary is not None:
                peak=f"{monitor.peak['cpu_core_pct']:.1f}%" if monitor.peak else '—'
                value=f'Recording · {monitor.count:,} samples · peak {peak} of one core · {monitor.spike_count:,} spikes'
                if summary.get()!=value:summary.set(value)
        for label,value in zip(self.labels,values):
            if label.cget('text')!=value:label.configure(text=value)
