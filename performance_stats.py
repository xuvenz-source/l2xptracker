"""Bounded in-process timings; never retain game text or images."""
import math,threading,time
from collections import deque
from contextlib import contextmanager

LIMIT=256
NAMES=('chat_ocr_call','chat_batch','history_table','history_detail','ui_tick','recognition_small','recognition_numeric','recognition_native','recognition_fallback','recognition_shared_item','recognition_shared_shadow','recognition_shared_item_strict','recognition_shared_consumable','recognition_shared_item_diagnosis','hud_paint','hud_buffer_alloc','hud_globe_render','hud_globe_present','evidence_frame','evidence_export')
ENGINES=('small','numeric','native','ocr','recovery','review','partial')
class PerformanceStats:
    def __init__(self):
        self.lock=threading.Lock();self.samples={k:deque(maxlen=LIMIT) for k in NAMES}
        self.counts={k:0 for k in NAMES};self.errors={k:0 for k in NAMES};self.queue_peak=0;self.inbox_peak=0;self.dropped_batches=0;self.dropped_rows=0;self.ui_messages=0
        self.recognition={k:0 for k in ENGINES};self.ocr_fallback_rows=0
    def record(self,name,elapsed,failed=False):
        if name not in self.samples or not math.isfinite(elapsed) or elapsed<0:return
        with self.lock:
            self.samples[name].append(elapsed*1000);self.counts[name]+=1;self.errors[name]+=bool(failed)
    @contextmanager
    def timed(self,name):
        start=time.perf_counter();failed=True
        try:
            yield
            failed=False
        finally:self.record(name,time.perf_counter()-start,failed)
    def record_recognition(self,engine):
        if engine in self.recognition:
            with self.lock:self.recognition[engine]+=1
    def record_ocr_fallback(self):
        with self.lock:self.ocr_fallback_rows+=1
    def observe_queue(self,depth):
        if type(depth) is int and depth>=0:
            with self.lock:self.queue_peak=max(self.queue_peak,depth)
    def observe_inbox(self,depth):
        if type(depth) is int and depth>=0:
            with self.lock:self.inbox_peak=max(self.inbox_peak,depth)
    def record_drop(self,rows):
        if type(rows) is int and rows>0:
            with self.lock:self.dropped_batches+=1;self.dropped_rows+=rows
    def record_ui_message(self):
        with self.lock:self.ui_messages+=1
    def report(self):
        with self.lock:
            data={k:(list(v),self.counts[k],self.errors[k]) for k,v in self.samples.items()}
            peak=self.queue_peak;inbox_peak=self.inbox_peak;dropped_batches=self.dropped_batches;dropped_rows=self.dropped_rows;ui_messages=self.ui_messages
            recognition=dict(self.recognition);fallback=self.ocr_fallback_rows
        out={}
        for k,(v,total,errors) in data.items():
            v.sort();n=len(v)
            def percentile(p):return round(v[max(0,math.ceil(n*p)-1)],3) if n else None
            out[k]=dict(calls=total,errors=errors,recent_samples=n,p50_ms=percentile(.5),p95_ms=percentile(.95))
        return dict(scope='Current process, latest 256 timing samples per operation; queue depth counts batches, not rows.',operations=out,recognition=dict(scope='Configured chat pipeline: emitted row outcomes, not session rewards; fallback includes ignored rows and recovery.',outcomes=recognition,ocr_fallback_rows=fallback),chat_queue_peak_batches=peak,ui_inbox_peak_messages=inbox_peak,chat_queue_dropped_batches=dropped_batches,chat_queue_dropped_rows=dropped_rows,ui_messages_processed=ui_messages)

performance=PerformanceStats()
