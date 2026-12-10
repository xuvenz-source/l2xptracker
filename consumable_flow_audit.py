"""Session-local diagnostic counters for consumable recognition and capture cadence.

Neither a long interval nor a rejected row proves a missed activation.
Only fixed category labels and integer counters are retained.
"""
import math
from threading import Lock

OUTCOMES = ('accepted_native', 'accepted_ocr', 'accepted_recovery',
            'accepted_other', 'review', 'other_output', 'no_output')
INTERVALS = ('up_to_50ms', '50_to_75ms', '75_to_100ms', '100_to_250ms',
             '250_to_500ms', 'over_500ms')


class ConsumableFlowAudit:
    def __init__(self):
        self.lock = Lock()
        self.outcomes = dict.fromkeys(OUTCOMES, 0)
        self.intervals = dict.fromkeys(INTERVALS, 0)
        self.max_interval_ms = 0.0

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
        return dict(schema=1, recognition_scope='Final configured recognition decisions '
                    'on exclusive consumable-colour rows; before worker and session accounting. '
                    'Shared hues, blank/unclassified rows and exceptions excluded. Counts are '
                    'observed decisions, not ground-truth activations.',
                    recognition_decisions=sum(outcomes.values()), outcomes=outcomes,
                    capture_scope='Time between accepted active chat frames in the continuous '
                    'confirmed-geometry audit cohort. Excludes known rebind, interruption, '
                    'clipping, alignment checks and resync; not a complete frame history.',
                    interval_samples=sum(intervals.values()), intervals=intervals,
                    max_interval_ms=maximum if sum(intervals.values()) else None)
