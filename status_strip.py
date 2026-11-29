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
        if now<self.next_sample:return
        self.next_sample=now+2
        queue=getattr(self.app,'jobs',None)
        depth=queue.qsize() if queue is not None and (self.app.running or self.app.pending) else 0
        stats=performance.report()['operations']['chat_ocr_call']
        values=telemetry_values(self.sampler.sample(wall=now),working_set(),depth,stats['p50_ms'])
        for label,value in zip(self.labels,values):
            if label.cget('text')!=value:label.configure(text=value)
