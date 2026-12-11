"""Research-only native chat frame admission and row-overlap observation.

No OCR subprocess, queue, event dispatch, reward interpretation, or persisted pixels.
Use one owner thread. A baseline is never a new chat row.
"""
from collections import Counter
import math
import numpy as np
from window_capture import MAX_AGE
from chat_style import row_alignment, aligned_rows, bottom_clipped, stabilize_alignment
from chat_row_overlap import overlap
from capture_continuity import exact_unique_overlap
from consumable_overlap_audit import anchored_consumable_shift
from native_row_preview import detached_rows, NativeRowPreview

VALID_CONTEXTS=frozenset(('focused','background_visible','background_obstructed'))


class ChatFrameFence:
    """Admission for latest-only detached RGB batches, with explicit resets."""
    def __init__(self, width, height):
        if any(type(v) is not int or v<=0 for v in (width,height)):
            raise ValueError('Invalid chat geometry')
        self.shape=(height,width,3)
        self.sequence=None
        self.generation=None
        self.tick=None
        self.receipt=None
        self.context=None
        self.blocked_at=-math.inf
        self.baseline=True

    def interrupt(self, now):
        self.blocked_at=max(self.blocked_at,now)
        self.baseline=True
        self.context=None

    def admit(self,batch,now,context):
        if context not in VALID_CONTEXTS:
            self.interrupt(now)
            return 'unavailable',None
        if batch is None:
            if self.context is not None and context!=self.context:
                self.interrupt(now)
                return 'context_reset',None
            if self.receipt is not None and now-self.receipt>MAX_AGE:
                self.interrupt(now)
                return 'expired',None
            return 'no_new_frame',None
        try:
            seq,gen,tick,received=batch.sequence,batch.generation,batch.source_tick,batch.received_at
            rgb=batch.crops.get('chat')
            if (any(type(v) is not int or v<0 for v in (seq,gen,tick))
                    or not seq or type(received) not in (int,float)
                    or not math.isfinite(received) or not math.isfinite(now)
                    or not isinstance(rgb,np.ndarray) or rgb.dtype!=np.uint8
                    or rgb.shape!=self.shape or 'chat' in batch.unavailable):
                raise ValueError('Invalid batch')
        except (AttributeError,TypeError,ValueError):
            self.interrupt(now)
            return 'invalid',None
        if received<=self.blocked_at or not 0<=now-received<=MAX_AGE:
            self.interrupt(now)
            return 'expired',None
        if self.sequence is not None:
            if seq<self.sequence or gen<self.generation or tick<self.tick or received<self.receipt:
                self.interrupt(now)
                return 'regression',None
            if seq==self.sequence:
                if (gen,tick,received)!=(self.generation,self.tick,self.receipt):
                    self.interrupt(now)
                    return 'regression',None
                if context!=self.context:
                    self.interrupt(now)
                    return 'context_reset',None
                return 'no_new_frame',None
            if tick==self.tick:
                self.interrupt(now)
                return 'regression',None
            if gen!=self.generation or received-self.receipt>MAX_AGE:
                self.baseline=True
        if context!=self.context:
            self.baseline=True
        status='baseline' if self.baseline else 'new_frame'
        self.sequence,self.generation,self.tick,self.receipt,self.context=seq,gen,tick,received,context
        self.baseline=False
        return status,rgb


class NativeChatShadow:
    """Use existing row masks and conservative exact positive overlap.

    Counters are observations, not reward counts or a live accuracy score.
    Geometry and uncertain context transitions always reset the baseline.
    """
    def __init__(self,region,pitch,colours,*,preview=None,deliver_rows=False,live_overlap=False,comparison_evidence=False):
        if type(pitch) is not int or not 10<=pitch<=40 or region['height']//pitch<3:
            raise ValueError('Invalid chat pitch')
        if not isinstance(colours,dict) or not colours:
            raise ValueError('Configured chat colours required')
        self.pitch=pitch
        self.colours=dict(colours)
        self.fence=ChatFrameFence(region['width'],region['height'])
        self.counts=Counter()
        self.preview=preview
        self.deliver_rows=bool(deliver_rows)
        # Keep research preview exact-only. Live ordinary rows use the
        # established desktop overlap decision, not an exact-pixel veto.
        self.live_overlap=live_overlap is True and self.deliver_rows
        self.comparison_evidence=comparison_evidence is True
        self.last_comparison=None
        self.continuity=0
        self.last_observation='unavailable'
        self.alignment=None
        self.last_alignment=None
        self.last_measurement=None
        self.old=None
        self.old_rgb=None
        self.old_received=None;self.overlap_failures=0

    def reset_source(self):
        height,width,_=self.fence.shape
        self.fence=ChatFrameFence(width,height)
        self.reset_rows()
        self.counts['source_resets']+=1
        if self.preview is not None:self.preview.last_sequence=None

    def reset_rows(self):
        self.continuity+=1
        self.alignment=None
        self.last_alignment=None
        self.last_measurement=None
        self.old=None
        self.old_rgb=None
        self.old_received=None;self.overlap_failures=0
        self.last_observation='unavailable'
        self.last_comparison=None

    def observe(self,batch,now,context):
        self.last_measurement=None;self.last_comparison=None
        status,rgb=self.fence.admit(batch,now,context)
        self.counts[status]+=1
        self.last_observation=status
        if status not in ('baseline','new_frame'):
            if status!='no_new_frame':self.reset_rows()
            self.last_observation=status
            return
        if status=='baseline':self.reset_rows()
        # A retry must not extend the original committed receipt window.
        # Check before every comparison, including an apparently exact return.
        if (self.live_overlap and self.old_received is not None
                and not 0<=batch.received_at-self.old_received<=MAX_AGE):
            self.counts['overlap_baseline_expired']+=1
            self.reset_rows()
        # Static pixels do not need another row mask or overlap calculation.
        if self.old_rgb is not None and np.array_equal(self.old_rgb,rgb):
            self.counts['identical_rgb']+=1
            if self.overlap_failures:self.counts['overlap_recovered_stationary']+=1
            self.old_received=batch.received_at;self.overlap_failures=0
            self.last_observation='valid'
            return
        if self.last_alignment is None or now-self.last_alignment>=2:
            measured=row_alignment(rgb,self.pitch,self.colours)
            self.last_alignment=now
            if not measured[2]:
                self.counts['unconfirmed_alignment']+=1
                self.reset_rows()
                self.last_measurement=(measured,measured,False,rgb.shape[:2])
                self.last_observation='unaligned'
                return
            # Match the established desktop aligner for harmless one-pixel
            # phase jitter; never retain a boundary crossing palette ink.
            stable=stabilize_alignment(self.alignment,measured,rgb,self.old_rgb,self.colours,
                                       exact_reassigned=self.live_overlap)
            if stable[:2]!=measured[:2]:self.counts['alignment_jitter_stabilized']+=1
            original=measured;measured=stable
            if self.alignment is not None and self.alignment[:2]!=measured[:2]:
                self.counts['alignment_changes']+=1
                self.continuity+=1
                self.old=None
                self.old_rgb=None
                self.old_received=None;self.overlap_failures=0
            self.alignment=measured
            self.last_measurement=(original,stable,False,rgb.shape[:2])
        if self.alignment is None or bottom_clipped(rgb,*self.alignment[:2],self.colours):
            self.counts['clipped_or_unaligned']+=1
            witness=self.last_measurement
            self.reset_rows()
            if witness is not None:
                self.last_measurement=(*witness[:2],True,witness[3])
            self.last_observation='clipped'
            return
        masks,rows=aligned_rows(rgb,*self.alignment[:2],self.colours)
        delivery=None;comparison_reason=None;shift=None
        self.last_observation='valid'
        if self.old is None:
            self.counts['row_baselines']+=1
            self.last_observation='row_baseline'
        else:
            shift=overlap(self.old,masks)
            if (self.live_overlap and shift is not None and self.last_measurement is None
                    and self.overlap_failures==0 and self.old_received is not None
                    and 0<batch.received_at-self.old_received<=MAX_AGE):
                ordinary=shift
                shift=anchored_consumable_shift(self.old,masks,rows,self.colours,ordinary)
                if shift!=ordinary:
                    self.counts['anchored_consumable_corrections']+=1
                    self.counts['anchored_additional_rows']+=shift-ordinary
            if shift is None:
                comparison_reason='unresolved_overlap'
                self.counts['unresolved_overlap']+=1
                self.last_observation='overlap_gap'
            elif shift==0:
                if np.array_equal(self.old,masks):
                    self.counts['stationary_overlap']+=1
                elif self.live_overlap:
                    # Desktop-equivalent zero shift never creates a row.
                    # Break exact continuity so a held prefix cannot bridge it.
                    self.counts['tolerated_stationary_overlap']+=1
                    self.continuity+=1
                    self.last_observation='stationary_tolerated'
                else:
                    self.counts['ambiguous_stationary_overlap']+=1
                    self.last_observation='overlap_gap'
            elif (exact:=exact_unique_overlap(self.old,masks,shift)) or self.live_overlap:
                self.counts['exact_positive_overlap' if exact else 'tolerated_positive_overlap']+=1
                if not exact:
                    self.continuity+=1;comparison_reason='tolerated_positive'
                self.counts['observed_new_rows']+=shift
                if self.preview is not None or self.deliver_rows:
                    try:
                        delivery=detached_rows(batch,context,rows,shift,
                            continuity=self.continuity if self.deliver_rows and exact
                            and not self.overlap_failures else None)
                        if self.preview is not None:self.preview.observe(delivery)
                    except Exception:
                        self.counts['preview_delivery_errors']+=1
                        self.counts['delivery_failed_rows']+=shift
                        self.last_observation='delivery_failed'
                        delivery=None
            else:
                comparison_reason='ambiguous_positive'
                self.counts['ambiguous_positive_overlap']+=1
                self.last_observation='overlap_gap'
        # Unresolved comparisons always break exact wrap continuity.
        # The bounded live retry below may recover ordinary physical rows.
        if self.last_observation in ('overlap_gap','delivery_failed'):
            self.continuity+=1
        if (self.comparison_evidence and comparison_reason is not None
                and self.old_rgb is not None):
            self.last_comparison=(self.old_rgb,rgb,self.alignment,comparison_reason,shift)
        # Only the live desktop-compatible path retries an unresolved
        # comparison. Retain the previously committed baseline, not the
        # possibly transitional image. No rows are admitted during retry.
        if self.live_overlap and comparison_reason=='unresolved_overlap':
            self.overlap_failures+=1
            if (self.overlap_failures<4 and self.old_received is not None
                    and 0<batch.received_at-self.old_received<=MAX_AGE):
                self.counts['overlap_retries']+=1
                return None
            self.counts['overlap_resyncs']+=1
        elif self.overlap_failures:
            self.counts['overlap_recoveries']+=1
        self.overlap_failures=0
        self.old=masks.copy()
        self.old_rgb=rgb.copy()
        self.old_received=batch.received_at
        return delivery if self.deliver_rows else None

    def report(self):
        return dict(self.counts)

    def preview_report(self):
        return self.preview.report() if self.preview is not None else None
