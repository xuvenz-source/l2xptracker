"""Research-only exact digit matching; not wired into live tracking."""
import string
import numpy as np


class ExperimentalDigits:
    """Require complete, distinct binary templates and two agreeing masks."""

    def __init__(self, templates):
        if set(templates) != set(string.digits):
            raise ValueError("All ten digit templates are required")
        self._lookup = {}
        for digit, mask in templates.items():
            key = self._key(mask)
            if key is None or key in self._lookup:
                raise ValueError("Invalid or ambiguous digit template")
            self._lookup[key] = digit

    @staticmethod
    def _key(mask):
        a = np.asarray(mask)
        if a.ndim != 2 or not a.size or a.dtype != np.bool_:
            return None
        ys, xs = np.nonzero(a)
        if not len(xs):
            return None
        a = a[ys.min():ys.max()+1, xs.min():xs.max()+1]
        return a.shape, np.packbits(a).tobytes()

    def read(self, mask):
        """Read a padded, isolated numeric word; reject clipping and ambiguity."""
        a = np.asarray(mask)
        if a.ndim != 2 or a.dtype != np.bool_ or min(a.shape) < 3:
            return None
        if a[0].any() or a[-1].any() or a[:,0].any() or a[:,-1].any():
            return None
        xs = np.flatnonzero(a.any(axis=0))
        if not len(xs):
            return None
        groups = np.split(xs, np.where(np.diff(xs)>1)[0]+1)
        if not 1 <= len(groups) <= 7:
            return None
        if any(not 1 <= right[0]-left[-1]-1 <= 4
               for left,right in zip(groups,groups[1:])):
            return None
        digits = []
        for group in groups:
            digit = self._lookup.get(self._key(a[:,group[0]:group[-1]+1]))
            if digit is None:
                return None
            digits.append(digit)
        if len(digits)>1 and digits[0]=='0':
            return None
        return int(''.join(digits))


def read_consensus(first, second, first_mask, second_mask):
    """Two independently thresholded template sets must agree; None means fallback."""
    a = first.read(first_mask)
    b = second.read(second_mask)
    return a if a is not None and a == b else None
