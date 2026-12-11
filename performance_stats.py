"""Bounded in-process timings; never retain game text or images."""
import math,threading,time
from collections import deque,Counter
from contextlib import contextmanager

LIMIT=256
NAMES=('chat_ocr_call','chat_batch','history_table','history_detail','ui_tick','recognition_small','recognition_numeric','recognition_native','recognition_fallback','recognition_shared_item','recognition_shared_shadow','recognition_shared_item_strict','recognition_shared_consumable','recognition_exact_consumable','recognition_exact_item','recognition_shared_item_diagnosis','hud_paint','hud_buffer_alloc','hud_globe_render','hud_globe_present','evidence_frame','evidence_export','recognition_shared_stack_partial','hud_update','hud_alpha_alloc','dashboard_refresh','startup_ui','startup_update_check','chat_overlap','chat_capture_validate','chat_capture_grab','chat_row_masks','vital_capture','vital_decode','vital_ocr','vital_ocr_prepare','vital_ocr_standard_masks','vital_ocr_alternate_masks','vital_ocr_call','player_status_worker','session_checkpoint','checkpoint_encode','checkpoint_commit','resource_export','tahoma_export','resource_export_dialog','tahoma_export_dialog','evidence_export_dialog','evidence_manual_export','evidence_snapshot','diagnostic_bundle','evidence_snapshot_prepare','diagnostic_bundle_prepare','resource_export_prepare','tahoma_export_prepare','evidence_manual_prepare','diagnostic_bundle_confirm','evidence_snapshot_confirm','evidence_manual_confirm','diagnostic_export_complete_dialog','diagnostic_cleanup_scan','diagnostic_cleanup_remove','archive_integrity_check','archive_manual_backup','monster_import_ocr','archive_automatic_backup','recognition_paired_reward_shadow','recognition_expanded_reward_shadow','target_evidence_poll','recognition_context_item_shadow','recognition_shot_token_shadow','recognition_reviewed_yellow_digit_shadow','recognition_reviewed_yellow_name_shadow','recognition_reviewed_blue_shadow','recognition_reviewed_green_name_shadow','recognition_native_composition_shadow','recognition_native_stack_shadow','native_region_context','native_region_dispatch','native_region_vitals','native_region_progress','native_region_target','native_region_character')
ENGINES=('small','numeric','native','ocr','recovery','review','partial')
VITAL_OUTCOMES=('standard_consensus','alternate_consensus','conflict','single_compatible_vote','fill_mismatch','no_parseable_pair','insufficient_remaining_votes')
VITAL_ACTIVITY=VITAL_OUTCOMES+('alternate_calls_skipped',)
VITAL_PASSES=('neutral_min_115','neutral_min_140','neutral_min_100','luminance_140','luminance_175')
VITAL_PASS_OUTCOMES=('compatible','fill_mismatch','unparseable','runtime_error','not_run')
class PerformanceStats:
    def __init__(self):
        self.lock=threading.Lock();self.samples={k:deque(maxlen=LIMIT) for k in NAMES}
        self.counts={k:0 for k in NAMES};self.errors={k:0 for k in NAMES};self.cpu_seconds={k:0.0 for k in NAMES};self.cpu_samples={k:0 for k in NAMES};self.wall_seconds={k:0.0 for k in NAMES};self.queue_peak=0;self.inbox_peak=0;self.dropped_batches=0;self.dropped_rows=0;self.ui_messages=0
        self.recognition={k:0 for k in ENGINES};self.ocr_fallback_rows=0
        self._operation_cache={}
        self.unread_batches=0;self.unread_rows=0
        self.chat_mask_reused=0;self.chat_mask_frames=0
        self.hud_focus_frames=0;self.hud_focus_rejections=0
        self.vital_conflict_attempts=0;self.vital_conflict_skipped_calls=0
        self.vital_outcomes=dict.fromkeys(VITAL_OUTCOMES,0)
        self.vital_pass_audit={name:dict.fromkeys(VITAL_PASS_OUTCOMES,0) for name in VITAL_PASSES}
        # Joint counts expose rescue paths without retaining any readings.
        self.vital_pass_paths=Counter()
        self.vital_input_audit=dict.fromkeys(('attempts','ocr_calls','distinct_inputs','repeated_inputs','accepted_distinct_support','accepted_repeated_only','abstained','same_input_conflicts'),0)
    def record(self,name,elapsed,failed=False,cpu=None):
        if name not in self.samples or not math.isfinite(elapsed) or elapsed<0:return
        with self.lock:
            self.samples[name].append(elapsed*1000);self.counts[name]+=1;self.errors[name]+=bool(failed)
            self.wall_seconds[name]+=elapsed
            if cpu is not None and math.isfinite(cpu) and cpu>=0:
                self.cpu_seconds[name]+=cpu;self.cpu_samples[name]+=1
    @contextmanager
    def timed(self,name):
        start=time.perf_counter();cpu_start=time.thread_time();failed=True
        try:
            yield
            failed=False
        finally:self.record(name,time.perf_counter()-start,failed,time.thread_time()-cpu_start)
    def record_recognition(self,engine):
        if engine in self.recognition:
            with self.lock:self.recognition[engine]+=1
    def record_ocr_fallback(self):
        with self.lock:self.ocr_fallback_rows+=1
    def record_vital_conflict(self,skipped_calls):
        if type(skipped_calls) is int and 0<=skipped_calls<=2:
            with self.lock:
                self.vital_conflict_attempts+=1
                self.vital_conflict_skipped_calls+=skipped_calls
                self.vital_outcomes['conflict']+=1
    def record_vital_outcome(self,outcome):
        if outcome in VITAL_OUTCOMES and outcome!='conflict':
            with self.lock:self.vital_outcomes[outcome]+=1
    def record_vital_input_audit(self,calls,distinct,supporting,accepted,conflict):
        if (any(type(x) is not int for x in (calls,distinct,supporting))
                or not 0<=supporting<=distinct<=calls<=5 or type(accepted) is not bool
                or type(conflict) is not bool or (accepted and not supporting)
                or (not accepted and supporting)):return
        with self.lock:
            d=self.vital_input_audit
            d['attempts']+=1;d['ocr_calls']+=calls;d['distinct_inputs']+=distinct
            d['repeated_inputs']+=calls-distinct
            d['accepted_distinct_support' if accepted and supporting>=2 else
              'accepted_repeated_only' if accepted else 'abstained']+=1
            d['same_input_conflicts']+=conflict
    def record_vital_pass_audit(self,outcomes,*,accepted=None):
        """Only completed attempts; stage order and labels are fixed."""
        if not isinstance(outcomes,tuple) or not 3<=len(outcomes)<=5:return
        if any(not isinstance(x,str) or x not in VITAL_PASS_OUTCOMES[:-1] for x in outcomes):return
        if accepted is not None and type(accepted) is not bool:return
        key=(outcomes[:3].count('compatible'),outcomes[3:].count('compatible'),len(outcomes),accepted)
        with self.lock:
            self.vital_pass_paths[key]+=1
            for i,name in enumerate(VITAL_PASSES):
                self.vital_pass_audit[name][outcomes[i] if i<len(outcomes) else 'not_run']+=1
    def observe_queue(self,depth):
        if type(depth) is int and depth>=0:
            with self.lock:self.queue_peak=max(self.queue_peak,depth)
    def observe_inbox(self,depth):
        if type(depth) is int and depth>=0:
            with self.lock:self.inbox_peak=max(self.inbox_peak,depth)
    def record_drop(self,rows):
        if type(rows) is int and rows>0:
            with self.lock:self.dropped_batches+=1;self.dropped_rows+=rows
    def record_unread_capture(self,batches,rows):
        if type(batches) is int and type(rows) is int and 0<batches<=rows:
            with self.lock:self.unread_batches+=batches;self.unread_rows+=rows
    def record_chat_mask_frame(self,reused):
        """Denominator and reuse count for revision-accepted configured captures."""
        with self.lock:
            self.chat_mask_frames+=1;self.chat_mask_reused+=bool(reused)
    def record_hud_focus_frame(self,rejected):
        """Count active HUD-group preflight outcomes, not panel visibility."""
        with self.lock:
            self.hud_focus_frames+=1;self.hud_focus_rejections+=bool(rejected)
    def record_ui_message(self):
        with self.lock:self.ui_messages+=1
    @staticmethod
    def _summary(values,total,errors,wall,cpu,cpu_samples):
        values.sort();n=len(values)
        def percentile(p):return round(values[max(0,math.ceil(n*p)-1)],3) if n else None
        return dict(calls=total,errors=errors,recent_samples=n,p50_ms=percentile(.5),p95_ms=percentile(.95),total_wall_ms=round(wall*1000,3),total_thread_cpu_ms=round(cpu*1000,3) if cpu_samples else None,thread_cpu_samples=cpu_samples)

    def cpu_snapshot(self,*,sparse=False,include_vital=False):
        """Cheap cumulative counters; sparse snapshots omit never-called timers.

        Retain called timers even with no measured CPU: their call baseline
        is needed if a later measurement has positive CPU. Canonical order
        is unchanged, including the tie order of resource attributions.
        """
        with self.lock:
            counters={k:(self.cpu_seconds[k],count) for k,count in self.counts.items()
                      if not sparse or count}
            if include_vital:
                vital=tuple(self.vital_outcomes[k] for k in VITAL_OUTCOMES)+(self.vital_conflict_skipped_calls,)
                return counters,vital
            return counters

    def operation(self,name):
        """Reuse a summary until this operation receives a new measurement."""
        with self.lock:
            count=self.counts[name]
            cached=self._operation_cache.get(name)
            if cached is not None and cached[0]==count:return dict(cached[1])
            data=(list(self.samples[name]),count,self.errors[name],self.wall_seconds[name],self.cpu_seconds[name],self.cpu_samples[name])
        result=self._summary(*data)
        # Do not hold the timing lock while sorting. A concurrently recorded
        # measurement must never be masked by publishing an older summary.
        with self.lock:
            if self.counts[name]==count:self._operation_cache[name]=(count,dict(result))
        return result

    def report(self):
        # All counters and histograms belong to the same locked snapshot.
        # Reuse unchanged summaries, but never mix a later operation() read
        # into this report or share mutable summary dictionaries with callers.
        data={};out={}
        with self.lock:
            for k,v in self.samples.items():
                count=self.counts[k];cached=self._operation_cache.get(k)
                if cached is not None and cached[0]==count:
                    out[k]=dict(cached[1])
                else:
                    data[k]=(list(v),count,self.errors[k],self.wall_seconds[k],self.cpu_seconds[k],self.cpu_samples[k])
            peak=self.queue_peak;inbox_peak=self.inbox_peak;dropped_batches=self.dropped_batches;dropped_rows=self.dropped_rows;ui_messages=self.ui_messages
            unread_batches=self.unread_batches;unread_rows=self.unread_rows
            chat_mask_reused=self.chat_mask_reused;chat_mask_frames=self.chat_mask_frames
            hud_focus_frames=self.hud_focus_frames;hud_focus_rejections=self.hud_focus_rejections
            recognition=dict(self.recognition);fallback=self.ocr_fallback_rows
            vital_conflicts=self.vital_conflict_attempts;vital_skips=self.vital_conflict_skipped_calls
            vital_outcomes=dict(self.vital_outcomes)
            vital_inputs=dict(self.vital_input_audit)
            vital_passes={k:dict(v) for k,v in self.vital_pass_audit.items()}
            vital_paths=[dict(standard_compatible=s,alternate_compatible=a,calls=c,accepted=ok,attempts=n)
                         for (s,a,c,ok),n in sorted(self.vital_pass_paths.items(),key=lambda kv:(*kv[0][:3],str(kv[0][3])))]
        for k,values in data.items():
            out[k]=self._summary(*values)
        # Cache only summaries still current after sorting outside the lock.
        if data:
            with self.lock:
                for k,values in data.items():
                    if self.counts[k]==values[1]:
                        self._operation_cache[k]=(values[1],dict(out[k]))
        out={k:out[k] for k in NAMES}
        return dict(scope='Current process, latest 256 wall-clock latency samples per operation; totals are lifetime. Thread CPU excludes child processes and waiting, and nested timers overlap: do not sum them. Queue depth counts batches, not rows.',operations=out,recognition=dict(scope='Configured chat pipeline: emitted row outcomes, not session rewards; fallback includes ignored rows and recovery.',outcomes=recognition,ocr_fallback_rows=fallback),vital_fallback=dict(scope='Lifetime fallback decisions; alternate_calls_skipped counts conflict-based omissions, unwinnable_calls_skipped counts the final pass omitted when two matching votes are impossible.',conflicting_attempts=vital_conflicts,alternate_calls_skipped=vital_skips,unwinnable_calls_skipped=vital_outcomes['insufficient_remaining_votes'],outcomes=vital_outcomes,completed_attempts=sum(vital_outcomes.values()),outcome_scope='Completed fallback decisions with known fill; excludes worker exceptions and calls without fill. No image or text retained.',input_audit=dict(scope='Comparison only: exact mask, dimensions, scale and PSM identity per completed attempt. Repeated inputs are not proven redundant calls; no duplicate-input OCR votes were skipped. Same-input conflicts include fill-incompatible parsed pairs.',**vital_inputs),pass_audit=dict(scope='Per preprocessing pass on completed fallback attempts. Compatible means parseable and fill-compatible, not independently verified. Runtime errors include timeouts. No raw readings or images retained.',passes=vital_passes,paths=vital_paths,path_scope='Joint compatible-vote counts, actual calls and accepted decision, not distinct input support. Null decision denotes legacy direct audit calls. Bounded count combinations only.')),hud_focus_preflight=dict(active_group_polls=hud_focus_frames,foreground_rejections=hud_focus_rejections,scope='Active HUD group polls with a target. Negative focus preflight vetoes display for this poll; positive preflight retains independent panel validation. Not a count of avoided native calls or measured CPU savings.'),chat_mask_reuse=dict(accepted_configured_captures=chat_mask_frames,accepted_exact_baseline_reuses=chat_mask_reused,scope='Accepted configured-palette captures reusing the exact committed RGB baseline and lattice. Alignment, clipping and overlap checks remain active. Not OCR votes or total capture attempts.'),chat_queue_peak_batches=peak,ui_inbox_peak_messages=inbox_peak,chat_queue_dropped_batches=dropped_batches,chat_queue_dropped_rows=dropped_rows,chat_queue_unread_batches=unread_batches,chat_queue_unread_rows=unread_rows,ui_messages_processed=ui_messages)

performance=PerformanceStats()
