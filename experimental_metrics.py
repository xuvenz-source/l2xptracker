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
