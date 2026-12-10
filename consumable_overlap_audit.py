"""Opt-in, count-only shadow audit of repeated consumable chat rows.

Exact mask hypotheses support a narrowly gated capture correction and
count-only shadow diagnostics. Stationary/ambiguous frames never create uses.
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

def repeated_tail_period(frame):
    """Detect identical adjacent rows or a complete alternating ABAB tail."""
    if frame.ndim!=3 or not 3<=len(frame)<=MAX_ROWS or frame.size>MAX_PIXELS:return 0
    if int(frame[-1].sum())<=12:return 0
    if np.array_equal(frame[-1],frame[-2]):return 1
    if (len(frame)>=4 and int(frame[-2].sum())>12
            and np.array_equal(frame[-1],frame[-3])
            and np.array_equal(frame[-2],frame[-4])):
        return 2
    return 0


def consumable_tail_period(frame,rows,colours):
    period=repeated_tail_period(frame)
    if period==1 and all(row_group(rows[i],colours)==('consumable',) for i in (-1,-2)):
        return 1
    if period==2:
        groups=[row_group(rows[i],colours) for i in (-4,-3,-2,-1)]
        if groups in ([('consumable',),('other',),('consumable',),('other',)],
                      [('other',),('consumable',),('other',),('consumable',)]):
            return 2
    return 0


def anchored_consumable_shift(old,new,rows,colours,live_shift):
    """Recover only an exact, uniquely anchored positive displacement.

    Called on uninterrupted stable geometry, after the ordinary detector.
    The exact candidate must increase the displacement and include an omitted
    exclusive consumable row; do not alter unrelated accepted shifts.
    Never count a stationary frame or infer a full repeating cycle from elapsed time.
    A unique active anchor must be present in both entire frames.
    """
    if (type(live_shift) is not int or live_shift<0 or old.shape!=new.shape or len(rows)!=len(new)
            or old.dtype!=np.bool_ or new.dtype!=np.bool_
            or new.ndim!=3 or not 3<=len(new)<=MAX_ROWS or new.size>MAX_PIXELS
            or live_shift>=len(new)-1):
        return live_shift
    # If the live displacement already matches exactly, no larger candidate
    # could be unique. Avoid the full hypothesis search on ordinary scrolling.
    if np.array_equal(old[live_shift:],new[:len(new)-live_shift]):return live_shift
    hypotheses=exact_hypotheses(old,new)
    anchored=[(shift,anchors) for shift,anchors in hypotheses if anchors]
    if len(anchored)!=1:return live_shift
    shift,anchors=anchored[0]
    # Short repeated suffixes can match by accident. Only a uniquely
    # anchored candidate retaining at least half of the visible rows may
    # supersede them, and no competing longer/equal overlap may exist.
    if (shift<=live_shift or shift>len(new)//2
            or any(other<shift for other,_ in hypotheses)):
        return live_shift
    # The normal recognition pipeline must still validate each incoming row.
    # Do not directly create cost events from colour or pixel matches.
    incoming_groups=[row_group(row,colours) for row in rows[-shift:]]
    omitted=incoming_groups[:shift-live_shift]
    if ('consumable',) not in omitted:return live_shift
    # An isolated bottom-row match is not enough: require a repeated tail,
    # or an actual incoming consumable above the bottom (e.g. damage follows).
    if not consumable_tail_period(new,rows,colours) and ('consumable',) not in incoming_groups[:-1]:
        return live_shift
    return shift


class ConsumableOverlapAudit:
    """Bounded counters only; no pixels, names, hashes or inferred activations."""
    def __init__(self):
        self.lock = Lock()
        self.counts = Counter()
        self.last_stationary_sample = None

    def observe(self, old, new, rows, colours, shift, reused, now, *, effective_shift=None):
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
            period=consumable_tail_period(new,rows,colours)
            delta = Counter(sampled_frames=1)
            if effective_shift is not None and effective_shift!=shift:
                delta['anchored_corrections'] += 1
                delta['additional_queued_row_candidates'] += effective_shift-(shift or 0)
                if not period:delta['nonperiodic_corrections'] += 1
            if period:
                delta['repeated_consumable_tail_samples'] += 1
                delta['adjacent_tail_samples' if period==1 else 'alternating_tail_samples'] += 1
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
                 'adjacent_tail_samples','alternating_tail_samples','anchored_corrections',
                 'additional_queued_row_candidates','nonperiodic_corrections',
                 'multiple_exact_overlaps', 'zero_and_positive_exact',
                 'unique_zero_exact', 'unique_positive_exact', 'unique_positive_with_anchor',
                 'anchored_disagreement', 'anchored_positive_live_zero',
                 'live_incoming_rows_on_repeated_tail', 'audit_errors')
        with self.lock:
            counts = {name: self.counts[name] for name in names}
        return dict(schema=2, scope='Session diagnostic shadow on continuous configured chat; '
                    'changed frames examined immediately; exact baseline reuse sampled at most four times per second. '
                    'Identical consumable-colour tail masks are not verified text or missed uses. '
                    'Anchored corrections count candidate rows queued through normal recognition, not proven uses.',
                    **counts)
