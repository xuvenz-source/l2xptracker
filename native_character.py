"""Experimental cross-field native character-name candidate reader.

The reviewed target font is a hypothesis for the calibrated player-name
field, not a verified character profile. No OCR, name guessing or session
identity authority. Never export names in diagnostics.
"""
from character_identity import clean_character,name_region_inside
from target_tracking import target_name_mask_details
from target_pairs_06357 import analyze
from native_region_scheduler import finite,VALID_CONTEXTS
from window_capture import MAX_AGE
from collections import Counter

MAX_GAP=2.5
# Closed reason vocabulary: no decoded names, glyph strings or exceptions.
NAME_REASONS=frozenset(('geometry','empty','full','edge_pixels','non_nested',
    'threshold_bounds','unreviewed_height','word_bounds','word_geometry','word_spacing',
    'no_common_segmentation','ambiguous','grammar','candidate'))


def character_reader(frame,region):
    if not name_region_inside(region,frame):return None
    x=region['left']-frame['left'];y=region['top']-frame['top']
    w=region['width'];h=region['height']
    counts=Counter()
    def read(crops):
        rgb=crops['player'][y:y+h,x:x+w]
        if rgb.shape!=(h,w,3):
            counts['geometry_mismatch']+=1;return None
        masks,reason=target_name_mask_details(rgb)
        result=analyze(masks,reason,followup=True)
        value=clean_character(result['candidate']) if result['reason']=='candidate' else None
        counts['candidate' if value is not None else 'grammar_rejected' if result['reason']=='candidate' else 'glyph_or_layout_abstained']+=1
        why=result['reason']
        if value is None:counts['reason_'+(why if why in NAME_REASONS else 'other')]+=1
        return value
    read.diagnostic_counts=counts
    return read


class CharacterCandidateContinuity:
    """Two separate exact candidates within one uninterrupted source key."""
    def __init__(self):
        self.counts=Counter();self.token=None;self.key=None
        self.pending=None;self.received=None;self.confirmed=False

    def interrupt(self):
        if self.pending is not None:self.counts['interruptions']+=1
        self.key=None;self.pending=None;self.received=None;self.confirmed=False

    def observe(self,candidate,token,now):
        # The scheduler's current token remains available between dispatches.
        # A missing candidate on a NEW token means abstention, whereas a
        # short-lived mailbox candidate expiring between 1 s reads is normal.
        if token is None:self.interrupt();return
        if self.token is not None and token<=self.token:
            if token<self.token:self.interrupt()
            return
        self.token=token
        self.counts['observations']+=1
        if candidate is None:
            self.counts['abstained']+=1;self.interrupt();return
        d=candidate.delivery
        if (d.group!='character' or d.token!=token or not finite(now)
                or not finite(d.received_at) or not 0<=now-d.received_at<=MAX_AGE
                or len(d.contexts)!=1 or d.contexts[0] not in VALID_CONTEXTS):
            self.counts['rejected']+=1;self.interrupt();return
        name=clean_character(candidate.values[0])
        if name is None:
            self.counts['abstained']+=1;self.interrupt();return
        key=(d.epoch,d.revision,d.generation,d.continuity,d.contexts)
        if (d.baseline or key!=self.key or self.received is None
                or not 0<d.received_at-self.received<=MAX_GAP):
            self.interrupt()
        if name!=self.pending:
            self.interrupt();self.pending=name;self.key=key
            self.counts['pending']+=1
        else:
            if not self.confirmed:self.counts['confirmed_runs']+=1
            self.confirmed=True
            self.counts[d.contexts[0]+'_agreeing']+=1
        self.received=d.received_at

    def report(self):
        return dict(counts=dict(self.counts),
                    scope='Cross-field glyph candidates only; no character identity authority.')
