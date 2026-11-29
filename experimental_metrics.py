"""Privacy-preserving comparison against the existing recognition result."""


def comparison(kind, candidate, event):
    """Existing OCR is a comparator, not verified ground truth."""
    if event is None:
        return 'both_unresolved' if candidate is None else 'experimental_only'
    if event[0] != kind or event[1] != 'You':
        return 'other_message' if candidate is None else 'category_conflict'
    expected = (event[3], event[4]) if kind == 'xp' else (event[3],)
    if candidate is None:
        return 'baseline_only'
    return 'agreement' if candidate == expected else 'value_conflict'


from collections import Counter
from threading import Lock


class ShadowMetrics:
    """Bounded, thread-safe process-local aggregate; no raw chat retained."""
    def __init__(self):
        self._lock = Lock()
        self._counts = Counter()
        self._elapsed = 0.0

    def record(self, outcome, elapsed_ms):
        if outcome not in ('agreement','experimental_only','baseline_only',
                           'value_conflict','category_conflict','both_unresolved','other_message'):
            return
        with self._lock:
            self._counts[outcome] += 1
            self._elapsed += elapsed_ms

    def snapshot(self):
        with self._lock:
            counts = dict(self._counts)
            total = sum(counts.values())
            pairs = counts.get('agreement',0) + counts.get('value_conflict',0)
            return dict(counts=counts,total=total,
                        agreement=counts.get('agreement',0)/pairs if pairs else None,
                        mean_ms=self._elapsed/total if total else None)


metrics = ShadowMetrics()
