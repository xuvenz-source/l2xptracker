"""Opt-in, count-only shadow audit of repeated consumable chat rows.

Exact mask hypotheses are observations, never accounting decisions. Even a
unique exact displacement can be misleading after repaint or resynchronisation.
"""
from collections import Counter
from threading import Lock
import numpy as np
from chat_style import row_group

MAX_ROWS = 64
MAX_PIXELS = 1_000_000
STATIONARY_SAMPLE_SECONDS = .25


def exact_hypotheses(old, new):
    """Return (displacement, unique shared active anchors) for exact overlaps.

    Require at least two active shared rows, like the live overlap detector.
    Count only anchors occurring once in each entire frame. No hash collisions:
    packed masks are compared as complete bytes, including blank row identity.
    """
    if (old.ndim != 3 or old.shape != new.shape or old.dtype != np.bool_
            or new.dtype != np.bool_ or not 3 <= len(old) <= MAX_ROWS
            or old.size > MAX_PIXELS):
        return ()
    n = len(old)
    def keys(frame):
        return tuple(row.tobytes() for row in np.packbits(frame.reshape(n, -1), axis=1))
    a, b = keys(old), keys(new)
    counts_a, counts_b = Counter(a), Counter(b)
    active = tuple(int(x) > 12 for x in new.sum(axis=(1, 2)))
    result = []
    for shift in range(n - 1):
        length = n - shift
        if sum(active[:length]) < 2 or a[shift:] != b[:length]:
            continue
        anchors = sum(on and counts_a[key] == counts_b[key] == 1
                      for key, on in zip(b[:length], active[:length]))
        result.append((shift, anchors))
    return tuple(result)


class ConsumableOverlapAudit:
    """Bounded counters only; no pixels, names, hashes or inferred activations."""
    def __init__(self):
        self.lock = Lock()
        self.counts = Counter()
        self.last_stationary_sample = None

    def observe(self, old, new, rows, colours, shift, reused, now):
        # Only the capture producer calls observe; exporters may read concurrently.
        # Exact baseline reuse is sampled, changed masks are examined immediately.
        try:
            if (old.ndim != 3 or new.shape != old.shape or not 3 <= len(new) <= MAX_ROWS
                    or old.dtype != np.bool_ or new.dtype != np.bool_
                    or new.size > MAX_PIXELS or len(rows) != len(new)):
                return
            if reused:
                if (self.last_stationary_sample is not None
                        and now - self.last_stationary_sample < STATIONARY_SAMPLE_SECONDS):
                    return
                self.last_stationary_sample = now
            repeated = (int(new[-1].sum()) > 12 and np.array_equal(new[-1], new[-2])
                        and row_group(rows[-1], colours) == ('consumable',)
                        and row_group(rows[-2], colours) == ('consumable',))
            delta = Counter(sampled_frames=1)
            if repeated:
                delta['repeated_consumable_tail_samples'] += 1
                delta['live_no_overlap' if shift is None else
                      'live_zero_shift' if shift == 0 else 'live_positive_shift'] += 1
                hypotheses = exact_hypotheses(old, new)
                positive = [s for s, _ in hypotheses if s > 0]
                if not hypotheses:
                    delta['no_exact_overlap'] += 1
                elif len(hypotheses) > 1:
                    delta['multiple_exact_overlaps'] += 1
                    if shift == 0 and positive and hypotheses[0][0] == 0:
                        delta['zero_and_positive_exact'] += 1
                else:
                    candidate, anchors = hypotheses[0]
                    delta['unique_zero_exact' if candidate == 0 else 'unique_positive_exact'] += 1
                    if candidate > 0 and anchors:
                        delta['unique_positive_with_anchor'] += 1
                        if shift != candidate:
                            delta['anchored_disagreement'] += 1
                            if shift == 0:
                                delta['anchored_positive_live_zero'] += 1
                if shift is not None and shift > 0:
                    delta['live_incoming_rows_on_repeated_tail'] += shift
            with self.lock:
                self.counts.update(delta)
        except Exception:
            # Diagnostic failures cannot interrupt capture or change totals.
            with self.lock:
                self.counts['audit_errors'] += 1

    def report(self):
        names = ('sampled_frames', 'repeated_consumable_tail_samples', 'live_no_overlap',
                 'live_zero_shift', 'live_positive_shift', 'no_exact_overlap',
                 'multiple_exact_overlaps', 'zero_and_positive_exact',
                 'unique_zero_exact', 'unique_positive_exact', 'unique_positive_with_anchor',
                 'anchored_disagreement', 'anchored_positive_live_zero',
                 'live_incoming_rows_on_repeated_tail', 'audit_errors')
        with self.lock:
            counts = {name: self.counts[name] for name in names}
        return dict(schema=1, scope='Session diagnostic shadow on continuous configured chat; '
                    'changed frames examined immediately; exact baseline reuse sampled at most four times per second. '
                    'Identical consumable-colour tail masks are not verified text or missed uses. '
                    'Exact displacement disagreements never change accounting.',
                    **counts)
