"""Explicit research entry point; not connected to the live tracker."""
from chat_native import HEIGHT, THRESHOLDS, colour_mask, recognise, recognise_mask


def recognise_experimental(row, kind, readers_by_size):
    """Return (values, source), or (None, 'fallback') for existing OCR.

    Readers are keyed by (message kind, observed chat size) and contain two independently
    calibrated digit readers in the order of the native colour thresholds.
    Verified native recognition always takes precedence.
    """
    native = recognise(row, kind)
    if native is not None:
        return native, 'native'
    if kind not in ('xp', 'adena') or row.ndim != 3 or row.shape[2] != 3 or not 12 <= row.shape[0] <= 26:
        return None, 'fallback'
    thresholds = THRESHOLDS[kind]
    masks = [colour_mask(row, kind, t) for t in thresholds]
    results = []
    for size in HEIGHT:
        readers = readers_by_size.get((kind, size))
        if readers is None or len(readers) != 2:
            continue
        try:
            reads = [recognise_mask(mask, size, kind, threshold, digit_reader=reader)
                     for mask, threshold, reader in zip(masks, thresholds, readers)]
        except Exception:
            return None, 'fallback'
        if reads[0] is not None and reads[0] == reads[1]:
            results.append(reads[0])
    if len(results) == 1:
        return results[0], 'experimental'
    return None, 'fallback'
