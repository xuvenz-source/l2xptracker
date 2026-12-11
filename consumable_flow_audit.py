"""Session-local diagnostic counters for consumable recognition and capture cadence.

Neither a long interval nor a rejected row proves a missed activation.
Only fixed category labels and integer counters are retained.
"""
import math
from collections import Counter
from chat_style import row_group
from threading import Lock

OUTCOMES = ('accepted_native', 'accepted_ocr', 'accepted_recovery',
            'accepted_other', 'review', 'other_output', 'no_output')
INTERVALS = ('up_to_50ms', '50_to_75ms', '75_to_100ms', '100_to_250ms',
             '250_to_500ms', 'over_500ms')


CONTINUITY_EXCLUSIONS = ('baseline','unconfirmed_geometry','clipped_bottom','visibility_return','prior_overlap_failure','rectangle_changed','alignment_sample','mask_context_changed')


class ConsumableFlowAudit:
    def __init__(self):
        self.lock = Lock()
        self.outcomes = dict.fromkeys(OUTCOMES, 0)
        self.intervals = dict.fromkeys(INTERVALS, 0)
        self.max_interval_ms = 0.0
        self.capture_counts = Counter()
        self.continuity_exclusions = Counter()

    def observe_interval(self, seconds):
        if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds < 0:
            return
        ms = seconds * 1000
        if not math.isfinite(ms):return
        index = next((i for i, limit in enumerate((50, 75, 100, 250, 500))
                      if ms <= limit), 5)
        with self.lock:
            self.intervals[INTERVALS[index]] += 1
            self.max_interval_ms = max(self.max_interval_ms, ms)

    def observe_queue(self, rows, colours, queued):
        """Classify actual job rows, not guessed new messages or visible history.

        The final row is relative to this job, not the physical viewport
        (a wrapped Sweeper prefix may have been split out of a frame).
        """
        try:
            delta = Counter()
            state = 'queued' if queued else 'dropped'
            delta[state+'_rows'] += len(rows)
            for index,row in enumerate(rows):
                if row_group(row,colours)!=('consumable',):continue
                delta[state+'_consumable_colour_rows'] += 1
                if index+1<len(rows):
                    delta[state+'_consumable_before_job_end'] += 1
            with self.lock:self.capture_counts.update(delta)
        except Exception:
            with self.lock:self.capture_counts['audit_errors']+=1

    def observe_frame(self, rows, shift, *, stable, reused, fast_requested, baseline=False):
        """Count capture decisions even when no OCR job is emitted."""
        delta=Counter(active_frames=1)
        if fast_requested:delta['fast_requested_frames']+=1
        if stable:delta['stable_frames']+=1
        if reused:delta['exact_rgb_reuse_frames']+=1
        delta['short_panel_frames' if 3<=rows<=8 else 'other_panel_frames']+=1
        if baseline:delta['baseline_frames']+=1
        elif shift is None:delta['no_overlap_frames']+=1
        elif shift==0:delta['zero_shift_frames']+=1
        else:
            delta['positive_shift_frames']+=1
            delta['incoming_row_candidates']+=shift
        with self.lock:self.capture_counts.update(delta)

    def observe_continuity(self, *, baseline, confirmed, clipped, returning,
                           recovering, rect_changed, measured, context_changed, resynced):
        """Count known interruptions to the strict comparison cohort.

        Reasons are nonexclusive; they describe capture conditions only.
        No pixel classification or new overlap calculation on this path.
        """
        reasons=(baseline,not confirmed,clipped,returning,recovering,
                 rect_changed,measured,context_changed)
        delta=Counter(name for name,on in zip(CONTINUITY_EXCLUSIONS,reasons) if on)
        if resynced:delta['resynchronised']+=1
        if delta:
            with self.lock:self.continuity_exclusions.update(delta)

    def observe_outcome(self, group, kind, event, engine):
        # Shared hues cannot identify consumables without a parsed event.
        # Restrict this cohort to physical rows with an unshared colour.
        if group != ('consumable',):
            return
        if kind is None:
            outcome = 'no_output'
        elif kind.startswith('uncertain'):
            outcome = 'review'
        elif (kind in ('line', 'template_line') and event
              and event[0] == 'consumable'):
            outcome = {'native': 'accepted_native', 'small': 'accepted_native',
                       'numeric': 'accepted_native', 'ocr': 'accepted_ocr',
                       'recovery': 'accepted_recovery'}.get(engine, 'accepted_other')
        else:
            outcome = 'other_output'
        with self.lock:
            self.outcomes[outcome] += 1

    def report(self):
        with self.lock:
            outcomes = dict(self.outcomes)
            intervals = dict(self.intervals)
            maximum = round(self.max_interval_ms, 3)
            exclusions = {name:self.continuity_exclusions[name] for name in (*CONTINUITY_EXCLUSIONS,'resynchronised')}
            capture = {name:self.capture_counts[name] for name in (
                'active_frames','fast_requested_frames','stable_frames','exact_rgb_reuse_frames',
                'short_panel_frames','other_panel_frames','baseline_frames','no_overlap_frames','zero_shift_frames',
                'positive_shift_frames','incoming_row_candidates','queued_rows','dropped_rows',
                'queued_consumable_colour_rows','dropped_consumable_colour_rows',
                'queued_consumable_before_job_end','dropped_consumable_before_job_end','audit_errors')}
        return dict(schema=3, capture_decisions=capture,
                    continuity_exclusions=exclusions,
                    continuity_scope='Nonexclusive reasons the strict overlap audit cohort may exclude an accepted frame. Resynchronised is a separate count of baseline resets after overlap failure, not a missed-message count.',
                    queue_scope='Actual submitted or dropped physical job rows, classified by exclusive configured hue; '
                    'not verified use text. Before-job-end means inside a multi-row OCR job, not viewport position. '
                    'A snapshot can include pending or in-flight recognition.', recognition_scope='Final configured recognition decisions '
                    'on exclusive consumable-colour rows; before worker and session accounting. '
                    'Shared hues, blank/unclassified rows and exceptions excluded. Counts are '
                    'observed decisions, not ground-truth activations.',
                    recognition_decisions=sum(outcomes.values()), outcomes=outcomes,
                    capture_scope='Time between accepted active chat frames in the continuous '
                    'confirmed-geometry audit cohort. Excludes known rebind, interruption, '
                    'clipping, alignment checks and resync; not a complete frame history.',
                    interval_samples=sum(intervals.values()), intervals=intervals,
                    max_interval_ms=maximum if sum(intervals.values()) else None)
