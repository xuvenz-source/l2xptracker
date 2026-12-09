"""Bounded capture-side lookahead for verified wrapped Sweeper rewards.

Hold at most one already observed physical row, never an inferred reward.
Link only a unique exact overlap with the same raw predecessor. If anything
is uncertain, release the prefix separately for ordinary review.
"""
import numpy as np
from sweeper import native_tail
from chat_style import row_group

MAX_WAIT=0.75


def exact_unique_overlap(old,new,shift):
    if old is None or old.shape!=new.shape or not 0<shift<len(new)-1:
        return False
    if not np.array_equal(old[shift:],new[:-shift]):return False
    for other in range(len(new)-1):
        if other==shift:continue
        if np.array_equal(old[other:],new[:len(new)-other]):return False
    return True


class SweepCaptureBuffer:
    def __init__(self):
        self.pending=None
        self.pending_context=None

    @staticmethod
    def _job(stamp,rows,segments):
        # Keep legacy jobs unchanged when diagnostic collection is off.
        return (stamp,rows,tuple(segments)) if any(c is not None for _,c in segments) else (stamp,rows)

    def flush(self):
        if self.pending is None:return []
        stamp,row,_=self.pending;context=self.pending_context
        self.pending=None;self.pending_context=None
        return [self._job(stamp,row[None],((1,context),))]

    @staticmethod
    def tail(row,colours):
        if not colours or colours.get('item','').upper()!='#00FF00':return None
        try:
            hint=native_tail(row)
            return hint if hint and row_group(row,colours)==('item',) else None
        except Exception:
            return None

    def observe(self,stamp,now,rows,old,new,shift,colours,continuous,*,context=None):
        """Return ordered, nonoverlapping jobs. Rows belong to the current frame.

        continuous is false after a gap, rebind, unconfirmed lattice or
        clipping. A pending row was captured earlier, so always release it
        on failure instead of losing the acquisition.
        """
        out=[]
        n=len(rows);original_shift=shift
        overlap_verified=None
        def unique_overlap():
            nonlocal overlap_verified
            if overlap_verified is None:
                overlap_verified=exact_unique_overlap(old,new,original_shift)
            return overlap_verified
        if self.pending is not None:
            when,prefix,deadline=self.pending
            valid=continuous and now<=deadline and 0<=shift<n and prefix.shape==rows.shape[1:]
            if valid and shift==0:
                valid=(np.array_equal(prefix,rows[-1]) and old is not None
                       and np.array_equal(old,new))
                if valid:return out
            elif (valid and np.array_equal(prefix,rows[-shift-1])
                  and unique_overlap()
                  and self.tail(rows[-shift],colours)=='continuation'):
                previous_context=self.pending_context
                self.pending=None;self.pending_context=None
                out.append(self._job(when,np.stack((prefix,rows[-shift])),((1,previous_context),(1,context))))
                shift-=1
            else:
                valid=False
            if self.pending is not None:out.extend(self.flush())
        if shift<=0:return out
        incoming=rows[-shift:]
        if continuous and self.tail(incoming[-1],colours)=='by using' and unique_overlap():
            self.pending=(stamp,incoming[-1].copy(),now+MAX_WAIT)
            self.pending_context=context
            incoming=incoming[:-1]
        if len(incoming):out.append(self._job(stamp,incoming.copy(),((len(incoming),context),)))
        return out
