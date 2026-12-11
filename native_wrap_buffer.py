"""Bounded cross-batch Sweeper lookahead for native chat.

Caller owns the source epoch and pause revision. Flush on every interruption,
timeout and before FIFO shutdown. Never submit predecessor pixels as new rows.
No queue ownership, OCR, reward decisions or native capture calls.
"""
from collections import Counter
import numpy as np
from capture_continuity import MAX_WAIT, SweepCaptureBuffer
from window_capture import MAX_AGE


class NativeWrapBuffer:
    def __init__(self,colours):
        self.colours=dict(colours)
        self.pending=None
        self.last_sequence=None
        self.counts=Counter()

    def flush(self):
        if self.pending is None:return []
        stamp,row,_,_,_,_,_=self.pending
        self.pending=None
        self.counts['released_prefixes']+=1
        return [(stamp,row[None])]

    def reset_source(self):
        out=self.flush()
        self.last_sequence=None
        return out

    def expire(self,now):
        if self.pending is not None and now>self.pending[2]:
            return self.flush()
        return []

    def observe(self,stamp,now,delivery):
        """Consume an admitted batch once; return ordered, disjoint OCR jobs."""
        seq=delivery.sequence
        if self.last_sequence is not None and seq<=self.last_sequence:
            self.counts['duplicate_or_regressed_batches']+=1
            return self.flush()
        self.last_sequence=seq
        if not 0<=now-delivery.received_at<=MAX_AGE:
            self.counts['expired_rows']+=len(delivery.rows)
            return self.flush()
        out=self.expire(now)
        rows=delivery.rows
        key=(delivery.generation,delivery.context,delivery.continuity)
        bridge=delivery.predecessor
        proof=(delivery.continuity is not None and bridge is not None)
        if self.pending is not None:
            when,prefix,deadline,generation,context,continuity,received=self.pending
            if (proof and key==(generation,context,continuity)
                    and 0<=delivery.received_at-received<=MAX_WAIT
                    and np.array_equal(prefix,bridge)
                    and SweepCaptureBuffer.tail(rows[0],self.colours)=='continuation'):
                self.pending=None
                out.append((when,np.stack((prefix,rows[0]))))
                self.counts['paired_prefixes']+=1
                rows=rows[1:]
            else:
                out.extend(self.flush())
        if len(rows) and proof and SweepCaptureBuffer.tail(rows[-1],self.colours)=='by using':
            deadline=delivery.received_at+MAX_WAIT
            self.pending=(stamp,rows[-1].copy(),deadline,*key,delivery.received_at)
            self.counts['held_prefixes']+=1
            rows=rows[:-1]
        if len(rows):
            # Detached native delivery arrays are already immutable. Avoid a
            # second allocation for the ordinary no-wrap path.
            if rows.flags.writeable:
                rows=rows.copy();rows.setflags(write=False)
            out.append((stamp,rows))
        return out

    def report(self):
        return dict(self.counts)
