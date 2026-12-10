"""Passive HP/MP sampling from the compact player frame. No game input."""
import re
from collections import Counter
import numpy as np
from PIL import Image,ImageOps
from performance_stats import performance
from glyph_core import unpack_mask

def inside(r,w,h):
    return isinstance(r,dict) and all(type(r.get(k)) is int for k in ('left','top','width','height')) and min(r['left'],r['top'])>=0 and min(r['width'],r['height'])>=3 and r['left']+r['width']<=w and r['top']+r['height']<=h

def clean_vitals(value,w,h):
    if not isinstance(value,dict):return None
    frame=value.get('frame')
    if not inside(frame,w,h) or not (frame['height']>=40 and frame['width']>=80 and frame['width']*frame['height']<=4_000_000):return None
    bars=value.get('bars')
    if not isinstance(bars,dict):return None
    hp,mp=bars.get('hp'),bars.get('mp')
    if not all(inside(r,frame['width'],frame['height']) for r in (hp,mp)):return None
    if hp['left']!=mp['left'] or hp['width']!=mp['width'] or hp['width']<65 or not 5<=hp['height']<=26 or not 5<=mp['height']<=26 or not 7<=mp['top']-hp['top']<=30 or hp['top']+hp['height']>mp['top']:return None
    return dict(frame=dict(frame),bars={'hp':dict(hp),'mp':dict(mp)})

def layout_from_regions(frame,regions):
    # The verified auto-fit supplies the level and XP rectangles in local
    # coordinates. Their anchors identify the compact native bar track.
    lv,xp=regions['level'],regions['percent']
    x=lv['left']-1;top=lv['top']+36
    width=2*(xp['left']+xp['width']//2-x)
    mp_top=xp['top']-11
    bars={k:dict(left=x,top=y,width=width,height=10) for k,y in (('hp',top),('mp',mp_top))}
    return clean_vitals(dict(frame=frame,bars=bars),frame['left']+frame['width'],frame['top']+frame['height'])

def crop_bar(rgb,r):
    x,y,w,h=(r[k] for k in ('left','top','width','height'))
    return rgb[y:y+h,x:x+w]

FILL_PROFILES={
    'hp':((95,45,50),(75,35,40),(55,25,30)),
    'mp':((100,85,45),(80,65,35),(60,45,25)),
}

# Research-only darker thresholds. They are deliberately outside FILL_PROFILES:
# no live estimator or OCR acceptance path consumes these masks.
DARK_DIAGNOSTIC_PROFILES={
    'hp':((35,15,20),(20,10,12)),
    'mp':((35,25,12),(20,12,8)),
}

def _dark_colour_evidence(channels,kind):
    profiles=[]
    for minimum,a,b in DARK_DIAGNOSTIC_PROFILES[kind]:
        mask=_fill_profile_mask(channels,(minimum,a,b))
        profiles.append(dict(channel_min_exclusive=minimum,
                             contrast_min_exclusive=[a,b],
                             packed_hex=np.packbits(mask).tobytes().hex(),
                             row_counts=mask.sum(1).tolist(),
                             column_counts=mask.sum(0).tolist()))
    return dict(scope='Research only: weaker chromatic masks may include background noise. No endpoint or fill authority.',profiles=profiles)


def _fill_colour_channels(bar,kind):
    """Exact signed contrasts, without widening an entire uint8 RGB crop."""
    if bar.dtype==np.uint8:
        r,g,b=bar.transpose(2,0,1)
        channel,a,c=(r,g,b) if kind=='hp' else (b,r,g)
        # Explicit signed subtraction prevents uint8 wraparound.
        return channel,np.subtract(channel,a,dtype=np.int16),np.subtract(channel,c,dtype=np.int16)
    # Preserve the original signed conversion for unusual callers.
    r,g,b=bar.astype(np.int16).transpose(2,0,1)
    return (r,r-g,r-b) if kind=='hp' else (b,b-r,b-g)

def _fill_profile_mask(channels,profile):
    channel,first,second=channels
    minimum,a,c=profile
    # The comparison creates an owned boolean buffer. Combine subsequent
    # comparisons in place to avoid allocating two intermediate AND masks.
    # Never write into shared signed contrasts or the original RGB crop.
    mask=channel>minimum
    mask &= first>a
    mask &= second>c
    return mask

class FillTrackReader:
    """Lazy colour work scoped to a single immutable current bar.

    The caller owns the RGB crop for the reader's lifetime. Never keep
    this reader in the monitor's persistent identity or diagnostic cache.
    """
    def __init__(self,bar,kind):
        self.bar=bar;self.kind=kind
        self._channels=None;self._masks={};self._geometry={};self._endpoint=None
        self._identity=None

    def identity(self):
        """One exact immutable crop key, shared by the two fill estimators."""
        if self._identity is None:
            bar=self.bar
            self._identity=(bar.shape,bar.dtype.str,bar.tobytes())
        return self._identity

    def channels(self):
        if self._channels is None:self._channels=_fill_colour_channels(self.bar,self.kind)
        return self._channels

    def mask(self,profile):
        if profile not in self._masks:
            self._masks[profile]=_fill_profile_mask(self.channels(),profile)
        return self._masks[profile]

    def geometry(self,profile):
        if profile not in self._geometry:
            mask=self.mask(profile)
            columns=mask.sum(0)
            self._geometry[profile]=(columns,*_fill_geometry(columns,mask.shape[0]))
        return self._geometry[profile]

    def endpoint(self):
        if self._endpoint is None:
            strong,weak=FILL_PROFILES[self.kind][:2]
            self._endpoint=_fixed_endpoint_fraction(self.mask(strong),lambda:self.mask(weak))
        return self._endpoint


def bar_fraction(bar,kind,*,_reader=None):
    """Estimate the coloured fill; abstain on blank or irregular pixels."""
    if bar.ndim!=3 or bar.shape[2]!=3 or bar.shape[0]<5 or bar.shape[1]<65:return None
    profile=FILL_PROFILES['hp' if kind=='hp' else 'mp'][0]
    if _reader is not None:return _reader.geometry(profile)[1]
    return _fill_from_mask(_fill_profile_mask(_fill_colour_channels(bar,kind),profile))

def _fill_from_mask(mask):
    """Production geometry policy; diagnostic reasons do not affect it."""
    return _fill_geometry(mask.sum(0),mask.shape[0])[0]

def _fill_geometry(columns,height):
    xs=np.flatnonzero(columns>=max(2,round(height*.3)))
    if not len(xs):return None,'no_qualified_columns'
    if xs[0]>max(5,round(height*.5)):return None,'left_anchor_missing'
    end=int(xs[-1])+1
    # Text overlays can obscure sections of the fill. A disconnected tail
    # or mostly empty region is not reliable evidence of a filled bar.
    if len(xs)/end<.5:return None,'sparse_coverage'
    if len(xs)>1 and np.max(np.diff(xs))>75:return None,'disconnected_coverage'
    return min(1.,end/len(columns)),'geometry_accepted'

def anchored_band_fraction(mask):
    """Diagnostic-only estimate from the left-anchored active height.

    Uses no numeric ratio and never authorizes a live fill or reading.
    """
    if (not isinstance(mask,np.ndarray) or mask.ndim!=2 or mask.dtype!=bool
            or not 5<=mask.shape[0]<=26 or not 65<=mask.shape[1]<=512):
        return None,'geometry'
    h,w=mask.shape
    # The left eight columns are outside the centre numeric text in
    # these recorded compact bars. Require a continuous strong anchor.
    active=np.flatnonzero(mask[:,:8].sum(1)>=4)
    if len(active)<max(5,(3*h+4)//5):return None,'weak_anchor'
    if active[-1]-active[0]+1!=len(active):return None,'split_anchor'
    # The anchor has already been proved contiguous. A slice avoids an
    # advanced-indexing copy of the same rows.
    columns=mask[int(active[0]):int(active[-1])+1].sum(0)
    qualifying=np.flatnonzero(columns>=max(2,round(len(active)*.3)))
    # Do not accept a detached island through the more permissive
    # historical 75-column gap limit. No interpolation of absent ink.
    if len(qualifying)>1 and np.max(np.diff(qualifying))>2*len(active):
        return None,'detached_tail'
    return _fill_geometry(columns,len(active))


def paired_endpoint_fraction(production,moderate):
    """Research-only endpoint estimate for dark, textured HP/MP tracks.

    A visible edge may occupy only a few rows, unlike the normal column
    coverage rule. Require nested masks, continuous left anchors, bounded
    gaps, and agreeing endpoints at the two fixed colour thresholds.
    No numeric ratio is consulted. The masks are correlated observations;
    even agreement is not an independent fill measurement or authority.
    """
    if (not isinstance(production,np.ndarray) or not isinstance(moderate,np.ndarray)
            or production.ndim!=2 or production.dtype!=bool or moderate.dtype!=bool
            or production.shape!=moderate.shape):
        return None,'geometry'
    h,w=production.shape
    if not 5<=h<=26 or not 65<=w<=512:return None,'geometry'
    if np.any(production & ~moderate):return None,'non_nested'
    active,reason=_endpoint_anchor(production)
    if active is None:return None,reason
    return _paired_endpoint_geometry(production,moderate,active)


def _fixed_endpoint_fraction(production,moderate_for):
    """One fixed-profile calculation, with lazy secondary mask allocation."""
    h,w=production.shape
    if not 5<=h<=26 or not 65<=w<=512:return None,'geometry'
    active,reason=_endpoint_anchor(production)
    if active is None:return None,reason
    return _paired_endpoint_geometry(production,moderate_for(),active)


def _endpoint_anchor(mask):
    h=mask.shape[0]
    active=np.flatnonzero(mask[:,:8].sum(1)>=4)
    if len(active)<max(5,(3*h+4)//5):return None,'weak_anchor'
    if active[-1]-active[0]+1!=len(active):return None,'split_anchor'
    return active,None


def _paired_endpoint_geometry(production,moderate,first_anchor):
    return _endpoint_geometry(production,moderate,first_anchor,(1,2))


def _endpoint_geometry(production,moderate,first_anchor,quorums):
    """Internal geometry after shape/nesting and first-anchor validation."""
    h,w=production.shape
    second,reason=_endpoint_anchor(moderate)
    if second is None:return None,reason
    bands=(first_anchor,second)
    endpoints=[]
    for mask,active,quorum in zip((production,moderate),bands,quorums):
        xs=np.flatnonzero(mask[int(active[0]):int(active[-1])+1].sum(0)>=quorum)
        if not len(xs) or xs[0]>max(5,round(h*.5)):return None,'left_anchor_missing'
        end=int(xs[-1])+1
        # Comparison-only hypotheses, selected on the 0.63.49 cohort.
        # Do not bridge a disconnected distant tail or sparse line of noise.
        if len(xs)/end<.35:return None,'sparse_endpoint'
        if len(xs)>1 and np.max(np.diff(xs))>h:return None,'detached_tail'
        endpoints.append(end)
    if abs(endpoints[0]-endpoints[1])>1:return None,'endpoint_disagreement'
    return min(endpoints)/w,'candidate'


def endpoint_fraction_for_bar(bar,kind,*,_reader=None):
    """Fixed paired colour estimate from the current full-track RGB crop.

    The experimental native rescue is its only prospective consumer.
    Neither the digit ratio nor OCR alternatives select this estimate.
    """
    if (kind not in FILL_PROFILES or getattr(bar,'ndim',None)!=3 or bar.shape[2]!=3
            or bar.dtype!=np.uint8 or not 5<=bar.shape[0]<=26
            or not 65<=bar.shape[1]<=512):
        return None
    reader=FillTrackReader(bar,kind) if _reader is None else _reader
    return reader.endpoint()[0]


def fill_colour_evidence(bar,kind,*,include_dark_control=False,_reader=None):
    """Opt-in comparison of full-track colour coverage, never a fill vote.

    Fixed bounded profiles, exact packed colour masks and column/row occupancy. No RGB,
    glyph pixels, character names or full player-frame images exported.
    The relaxed masks are hypotheses, not verified bar measurements.
    Sampled native successes may explicitly request darker control masks.
    """
    if (kind not in ('hp','mp') or getattr(bar,'ndim',None)!=3 or bar.shape[2]!=3
            or bar.dtype!=np.uint8 or not 5<=bar.shape[0]<=26
            or not 65<=bar.shape[1]<=512):
        return None
    reader=FillTrackReader(bar,kind) if _reader is None else _reader
    results=[];anchored=None;endpoint=None
    for label,profile in zip(('production','moderate','relaxed'),FILL_PROFILES[kind]):
        minimum,a,c=profile
        mask=reader.mask(profile)
        columns,fraction,reason=reader.geometry(profile)
        if label=='production':
            candidate,anchor_reason=anchored_band_fraction(mask)
            anchored=dict(candidate_fraction=candidate,geometry_reason=anchor_reason,profile='production')
        elif label=='moderate':
            candidate,endpoint_reason=reader.endpoint()
            endpoint=dict(candidate_fraction=candidate,geometry_reason=endpoint_reason,profiles=['production','moderate'])
        results.append(dict(profile=label,channel_min_exclusive=minimum,
                            contrast_min_exclusive=[a,c],
                            column_counts=columns.tolist(),row_counts=mask.sum(1).tolist(),
                            packed_hex=np.packbits(mask).tobytes().hex(),
                            candidate_fraction=fraction,geometry_reason=reason))
    report=dict(height=bar.shape[0],width=bar.shape[1],profiles=results,
                anchored_band_comparison=anchored,
                paired_endpoint_comparison=endpoint,
                scope='Comparison-only full-bar colour masks and occupancy. Row-major packed bits, zero padding. Relaxed profiles never authorize a value.')
    # Missing-fill research needs successful reference masks too, so that
    # dark background noise is not mistaken for a recovered endpoint.
    # Only the bounded, opted-in success sampler requests this extra work.
    if (include_dark_control or (results[0]['candidate_fraction'] is None and
            endpoint['geometry_reason']=='weak_anchor')):
        report['dark_colour_comparison']=_dark_colour_evidence(reader.channels(),kind)
    return report


def parse_pair(text):
    m=re.fullmatch(r'\s*([0-9]{1,7})\s*/\s*([0-9]{1,7})\s*',text)
    if not m:return None
    current,maximum=map(int,m.groups())
    return (current,maximum) if 0<=current<=maximum and maximum>0 else None

def compatible_counts(readings,fraction):
    if fraction is None:return Counter()
    return Counter(p for text in readings if (p:=parse_pair(text)) and abs(p[0]/p[1]-fraction)<=.04)

def consensus(counts):
    if len(counts)==1 and next(iter(counts.values()))>=2:return next(iter(counts))
    return None

def verified_pair(readings,fraction):
    return consensus(compatible_counts(readings,fraction))

def current_pair(fraction,seen_fraction,pair,age):
    """Use the same fill tolerance as OCR, but invalidate on actual fill movement."""
    if fraction is None or seen_fraction is None or pair is None or age>4 or age<0:return None
    if abs(fraction-seen_fraction)>.012 or abs(pair[0]/pair[1]-fraction)>.04:return None
    return pair

def _vital_center(bar):
    w=bar.shape[1]
    return bar[:,max(0,w//2-50):min(w,w//2+50)]


def _vital_neutral_channels(a):
    r,g,b=(a if a.dtype==np.uint8 else a.astype(np.int16)).transpose(2,0,1)
    minimum=np.minimum(np.minimum(r,g),b)
    neutral=np.maximum(np.maximum(r,g),b)
    # Same signed/unsigned arithmetic as the previous mask builder.
    np.subtract(neutral,minimum,out=neutral)
    return r,g,b,minimum,neutral


def _vital_gray(r,g,b):
    if r.dtype==np.uint8:
        # Integer luminance formula, not PIL L.
        gray=np.multiply(r,299,dtype=np.int32)
        work=np.multiply(g,587,dtype=np.int32)
        np.add(gray,work,out=gray)
        np.multiply(b,114,dtype=np.int32,out=work)
        np.add(gray,work,out=gray)
        np.floor_divide(gray,1000,out=gray)
        return gray
    return (r.astype(np.int32)*299+g.astype(np.int32)*587+b.astype(np.int32)*114)//1000


def _standard_masks(minimum,neutral):
    tight=neutral<=45
    return tuple((minimum>=t)&tight for t in (115,140,100))


def _alternate_masks(r,g,b,neutral):
    gray=_vital_gray(r,g,b);loose=neutral<=80
    return tuple((gray>=t)&loose for t in (140,175))


def vital_masks(bar):
    r,g,b,minimum,neutral=_vital_neutral_channels(_vital_center(bar))
    return _standard_masks(minimum,neutral)+_alternate_masks(r,g,b,neutral)


def vital_signature(bar):
    """Identity of exact OCR inputs, with early sparse-key selection.

    The strongest mask of each threshold family is a subset of every
    weaker mask in that family. Its occupancy alone proves whether the
    old any-mask-sparse rule applies. The actual OCR worker still builds
    all requested masks on the raw path.
    """
    crop=_vital_center(bar)
    r,g,b,minimum,neutral=_vital_neutral_channels(crop)
    tight=neutral<=45
    strong=(minimum>=140)&tight
    if np.count_nonzero(strong)<20:return ('raw',crop.shape,crop.tobytes())
    gray=_vital_gray(r,g,b);loose=neutral<=80
    bright=(gray>=175)&loose
    if np.count_nonzero(bright)<20:return ('raw',crop.shape,crop.tobytes())
    masks=((minimum>=115)&tight,strong,(minimum>=100)&tight,(gray>=140)&loose,bright)
    return (masks[0].shape,*(np.packbits(mask).tobytes() for mask in masks))

def compatible_pair(pair,fraction):
    return pair is not None and fraction is not None and abs(pair[0]/pair[1]-fraction)<=.04

def _packed_ocr_inputs(bar,signature):
    """Return exact packed masks only for the monitor's supported key."""
    h,w=bar.shape[:2]
    shape=(h,min(w,100))
    if (isinstance(signature,tuple) and len(signature)==6 and signature[0]==shape
            and all(type(bits) is bytes and len(bits)==(shape[0]*shape[1]+7)//8 for bits in signature[1:])):
        return shape,signature[1:]
    return None


def _unpack_ocr_family(shape,packed,decoded):
    masks=[]
    for bits in packed:
        if bits not in decoded:decoded[bits]=unpack_mask(bits,*shape)
        masks.append(decoded[bits])
    return tuple(masks)


def ocr_mask_inputs(bar,signature=None):
    """Reuse the monitor's exact packed inputs for the same captured bar.

    The signature is an internal, immutable snapshot from vital_signature,
    not a caller-supplied recognition hint. Raw/sparse keys and unsupported
    shapes retain the original RGB preprocessing path.
    """
    supplied=_packed_ocr_inputs(bar,signature)
    if supplied is not None:
        shape,packed=supplied
        return _unpack_ocr_family(shape,packed,{}),packed
    masks=vital_masks(bar)
    return masks,tuple(np.packbits(mask).tobytes() for mask in masks)


def _ocr_mask_stages(bar,signature):
    """Yield standard and alternate families lazily, preserving exact inputs.

    The caller always consumes the three standard votes first. Alternate
    luminance computation (or packed mask unpacking) is deferred until
    consensus actually needs it. No mask or OCR vote is shared across
    captures, and the two families use different OCR configurations.
    """
    supplied=_packed_ocr_inputs(bar,signature)
    if supplied is not None:
        shape,packed=supplied
        decoded={}
        for start,stop in ((0,3),(3,5)):
            family=packed[start:stop]
            yield _unpack_ocr_family(shape,family,decoded),family
        return
    r,g,b,minimum,neutral=_vital_neutral_channels(_vital_center(bar))
    masks=_standard_masks(minimum,neutral)
    yield masks,tuple(np.packbits(mask).tobytes() for mask in masks)
    del minimum,masks
    masks=_alternate_masks(r,g,b,neutral)
    yield masks,tuple(np.packbits(mask).tobytes() for mask in masks)


def read_vital_pair(bar,fraction,*,signature=None,short_circuit=False):
    """Use isolated white digits and require two matching, fill-checked reads."""
    if fraction is None:return None
    import pytesseract
    stages=_ocr_mask_stages(bar,signature)
    counts=Counter()
    any_parseable=False
    # Audit exact preprocessing identities without skipping any existing
    # OCR call. Different thresholds may produce the very same image.
    input_votes={}
    calls=0;pass_outcomes=[]
    def finish(answer):
        supporting=sum(answer is not None and answer in votes for votes in input_votes.values())
        conflict=any(len(votes)>1 for votes in input_votes.values())
        performance.record_vital_input_audit(calls,len(input_votes),supporting,answer is not None,conflict)
        performance.record_vital_pass_audit(tuple(pass_outcomes),accepted=answer is not None)
        return answer
    # Compute the exact keys once. Keep a prepared image only if it has
    # another scheduled use (including non-adjacent identical masks).
    # The two alternate masks have a different scale/PSM; never reuse
    # across those configurations. All actual OCR votes still execute.
    identities=();remaining=Counter();prepared_images={};masks=()
    def prepare_stage(psm,scale):
        nonlocal masks,identities,remaining
        operation='vital_ocr_standard_masks' if psm==7 else 'vital_ocr_alternate_masks'
        with performance.timed(operation):
            masks,packed=next(stages)
            identities=tuple((mask.shape,bits,psm,scale) for mask,bits in zip(masks,packed))
            remaining=Counter(identities)
            prepared_images.clear()
    def read(index):
        nonlocal calls,any_parseable
        mask=masks[index]
        identity=identities[index]
        _,_,psm,scale=identity
        prepared=prepared_images.get(identity)
        if prepared is None:
            with performance.timed('vital_ocr_prepare'):
                im=Image.fromarray(np.where(mask,np.uint8(0),np.uint8(255)))
                prepared=ImageOps.expand(im.resize((im.width*scale,im.height*scale),Image.Resampling.LANCZOS),border=12,fill=255)
        remaining[identity]-=1
        if remaining[identity]:
            prepared_images[identity]=prepared
        else:
            prepared_images.pop(identity,None)
        votes=input_votes.setdefault(identity,set())
        calls+=1
        try:
            with performance.timed('vital_ocr_call'):
                text=pytesseract.image_to_string(prepared,config=f'--psm {psm} -c tessedit_char_whitelist=0123456789/',timeout=2)
            pair=parse_pair(text)
            # Parse once per successful OCR invocation. Update the same
            # compatible-vote counter incrementally; no raw strings retained.
            if pair is None:
                pass_outcomes.append('unparseable')
            else:
                any_parseable=True
                votes.add(pair)
                if abs(pair[0]/pair[1]-fraction)<=.04:
                    counts[pair]+=1
                    pass_outcomes.append('compatible')
                else:pass_outcomes.append('fill_mismatch')
        except RuntimeError:
            pass_outcomes.append('runtime_error')
    # Stop at the original three-mask consensus, or try the two
    # alternate luminance masks if necessary. Do not skip a conflicting
    # third standard read just because the first two matched.
    prepare_stage(7,6)
    for i in range(3):read(i)
    answer=consensus(counts)
    if answer is not None:
        performance.record_vital_outcome('standard_consensus')
        return finish(answer)
    # Once two distinct fill-compatible pairs exist, adding further votes
    # cannot make the existing unanimous-compatible consensus succeed.
    # Still execute all three original standard reads before this check.
    if len(counts)>1:
        performance.record_vital_conflict(2)
        return finish(None)
    prepare_stage(8,8)
    for i in range(2):
        read(i)
        if len(counts)>1:
            performance.record_vital_conflict(1-i)
            return finish(None)
        if short_circuit and i==0 and not counts:
            # One remaining read cannot produce two agreeing compatible
            # votes. Distinguish the incomplete observation from a full
            # five-pass fill mismatch or single-vote outcome.
            performance.record_vital_outcome('insufficient_remaining_votes')
            return finish(None)
    answer=consensus(counts)
    outcome=('alternate_consensus' if answer is not None else
             'single_compatible_vote' if counts else
             'fill_mismatch' if any_parseable else 'no_parseable_pair')
    performance.record_vital_outcome(outcome)
    return finish(answer)

DISPLAY_MODES=('Value','Percent','Both')

def display_value(fraction,pair=None,mode='Both'):
    """Keep the chosen format even when exact OCR is temporarily unavailable."""
    exact=f'{pair[0]}/{pair[1]}' if fraction is not None and pair is not None else '—'
    percent=('—' if fraction is None else
             f'{round(pair[0]*100/pair[1])}%' if pair is not None else f'~{round(fraction*100)}%')
    if mode=='Value':return exact
    if mode=='Percent':return percent
    return exact+' - '+percent

