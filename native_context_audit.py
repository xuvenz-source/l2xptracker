"""Opt-in scalar chat-stage observations, not reward or compositor proof."""
from collections import Counter
import math
from window_capture import MAX_AGE

CONTEXTS=('focused','background_visible','background_obstructed','unverified')
STATUS_BUCKETS=frozenset(('queued','no_rows','row_baseline','row_gap','row_wait',
    'source_baseline','queue_full','expired_before_queue','row_delivery_failed',
    'context_wait','paused','focus_wait','revision_discarded','stalled',
    'window_unavailable','retry_wait','stopped'))


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


class NativeContextAudit:
    def __init__(self):
        self.counts={k:Counter() for k in CONTEXTS}
        self.seconds={k:0. for k in CONTEXTS}
        self.last=None

    def observe(self,context,status,poll,revision,validated,rows,now):
        context=context if context in CONTEXTS[:-1] else 'unverified'
        counts=self.counts[context]
        counts['steps']+=1
        counts['status_'+(status if status in STATUS_BUCKETS else 'other')]+=1
        if context=='unverified':
            self.last=None;return
        if type(rows) is int and rows>0:
            counts['physical_rows_offered']+=rows
        key=(context,revision,getattr(poll,'epoch',None))
        if (getattr(poll,'status',None)=='no_new_frame' and status in ('queued','no_rows')):
            counts['no_new_frame_polls']+=1
            if (self.last is not None and self.last[0][:3]==key and finite(now)
                    and 0<=now-self.last[1]<=MAX_AGE):
                return
            self.last=None;return
        batch=getattr(poll,'batch',None)
        received=getattr(batch,'received_at',None)
        generation=getattr(batch,'generation',None)
        if (getattr(poll,'status',None)!='frame' or not finite(received) or not finite(now)
                or not 0<=now-received<=MAX_AGE or type(generation) is not int):
            self.last=None;return
        counts['policy_checked_fresh_polls']+=1
        if validated is not True or status not in ('queued','no_rows'):
            self.last=None;return
        counts['validated_fresh_frames']+=1
        key=(*key,generation)
        if self.last is not None and self.last[0]==key:
            elapsed=received-self.last[1]
            if 0<elapsed<=MAX_AGE:self.seconds[context]+=elapsed
            elif elapsed<=0:
                counts['nonadvancing_receipts']+=1
                self.last=None;return
        self.last=(key,received)

    def report(self):
        return dict(schema=1,contexts={
            k:dict(steps=0,physical_rows_offered=0,policy_checked_fresh_polls=0,
                   validated_fresh_frames=0,**{}) | dict(v) |
                dict(validated_receipt_seconds=round(self.seconds[k],6))
            for k,v in self.counts.items()},
            scope='Revision/context-checked chat stage only; unverified includes early exits. Rows offered before wrapping/queue may be held or dropped; not reward accuracy. Receipt time is bounded between validated frames of the same context, revision, source epoch and generation, not session active time or proof of compositor opacity.')
