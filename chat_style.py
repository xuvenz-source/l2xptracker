"""User-selected chat palette and row pitch; passive pixel matching only."""
import re
from functools import lru_cache
import numpy as np
from preferences import read_preferences, write_preference

TEXT_SIZES={'Small':16,'Medium':17,'Large':19}
DEFAULT_COLOURS={'xp':'#B09B79','adena':'#FFFF00','item':'#FFFF00','consumable':'#B09B79','other':'#B09B79'}
CUSTOM_COLOURS={'xp':'#FF00FF','adena':'#FFFF00','item':'#00FF00','consumable':'#00AAFF','other':'#B09B79'}
LABELS={'xp':'XP / SP','adena':'Adena','item':'Items','consumable':'Consumables','other':'Other messages'}

def validate_colours(colours):
    if not isinstance(colours,dict):raise ValueError('Expected a colour mapping.')
    result={}
    for key in DEFAULT_COLOURS:
        value=colours.get(key)
        if not isinstance(value,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',value.strip()):
            raise ValueError(f'{LABELS[key]}: enter a hex colour such as #FF00FF.')
        result[key]=value.strip().upper()
    return result

def validate_style(value):
    if not isinstance(value,dict):raise ValueError('Invalid chat settings.')
    colours=validate_colours(value.get('colours'))
    size=value.get('size')
    if size not in (*TEXT_SIZES,'Manual'):raise ValueError('Select a text size.')
    pitch=value.get('pitch')
    if size!='Manual':pitch=TEXT_SIZES[size]
    if type(pitch) is not int or not 10<=pitch<=40:raise ValueError('Manual line spacing must be 10–40 px.')
    return dict(colours=colours,size=size,pitch=pitch)

def load_style(path=None, fallback_pitch=18):
    value=read_preferences(path).get('chat_style')
    try:return validate_style(value)
    except ValueError:
        # Preserve any old calibration while making the vanilla palette the default.
        if type(fallback_pitch) is not int or not 10<=fallback_pitch<=40:fallback_pitch=18
        size=next((k for k,v in TEXT_SIZES.items() if v==fallback_pitch),'Manual')
        return dict(colours=dict(DEFAULT_COLOURS),size=size,pitch=fallback_pitch)

def save_style(value,path=None):
    value=validate_style(value);write_preference('chat_style',value,path)
    return value

def palette_groups(colours):
    grouped={}
    for kind,colour in colours.items():grouped.setdefault(colour,[]).append(kind)
    return {colour:tuple(kinds) for colour,kinds in grouped.items()}

def pixel_masks(rgb,colours,tolerance=40):
    """Exact nearest-colour ownership, with first-palette-entry tie breaking.

    The normal uint8 RGB path uses 2D channel operations and a running
    winner rather than allocating a distance stack. The generic reference
    path preserves behaviour for unusual input formats.
    """
    image=np.asarray(rgb)
    groups=palette_groups(colours)
    if image.dtype!=np.uint8 or image.ndim!=3 or image.shape[-1]!=3 or not groups or not 0<=tolerance<=255:
        return _reference_masks(rgb,colours,tolerance)
    # One unique configured colour has no ownership competition. The
    # exact membership path avoids signed channels and winner arrays.
    if len(groups)==1:
        return {next(iter(groups.values())):palette_union(image,colours,tolerance)}
    winner,_=_pixel_ownership(image,groups,tolerance)
    return {kinds:winner==i for i,kinds in enumerate(groups.values())}


def _pixel_ownership(image,groups,tolerance):
    """Nearest eligible owner and its distance; tie order is unchanged."""
    channels=tuple(np.moveaxis(image.astype(np.int16),-1,0))
    brightest=np.maximum(np.maximum(channels[0],channels[1]),channels[2])
    best=np.full(image.shape[:2],32767,dtype=np.int16)
    # Configured palettes have five roles. A byte per pixel is enough
    # for the owner index and an unassigned sentinel. Preserve generic
    # behaviour for callers with more than 255 distinct colours.
    compact=len(groups)<=255
    winner=np.full(image.shape[:2],255 if compact else -1,dtype=np.uint8 if compact else np.int32)
    for i,(target,bright,chroma) in enumerate(_ownership_plan(tuple(groups))):
        distance=np.abs(channels[0]-target[0])
        np.maximum(distance,np.abs(channels[1]-target[1]),out=distance)
        np.maximum(distance,np.abs(channels[2]-target[2]),out=distance)
        closer=(distance<=tolerance)&(distance<best)
        if bright is not None:closer &= brightest>=bright
        if chroma is not None:
            hi,lo,minimum=chroma
            closer &= channels[hi]-channels[lo]>=minimum
        # Strict comparison preserves the first colour on equal distance.
        np.copyto(best,distance,where=closer)
        np.copyto(winner,np.uint8(i) if compact else i,where=closer)
    return winner,best


def row_palette_reader(rgb,colours):
    """Share one nearest eligible owner calculation for one chat row.

    All three configured OCR tolerances use identical brightness and
    chroma predicates. The closest eligible owner at 55 is therefore
    also the closest at 40 or 30 if its distance is within that limit.
    Ties keep original palette order. Other inputs use the old matcher.
    No OCR calls or independent votes are cached.
    """
    image=np.asarray(rgb)
    # Freeze palette order for the duration of this row.
    colours=dict(colours)
    groups=palette_groups(colours)
    supported=(image.dtype==np.uint8 and image.ndim==3 and
               image.shape[-1]==3 and 1<len(groups)<=255)
    owned=None
    indices={kinds:i for i,kinds in enumerate(groups.values())}
    def ownership():
        nonlocal owned
        if owned is None:owned=_pixel_ownership(image,groups,55)
        return owned
    def read(tolerance=40):
        if not supported or tolerance not in (30,40,55):
            return pixel_masks(image,colours,tolerance)
        winner,best=ownership()
        within=best<=tolerance
        return {kinds:(winner==i)&within for kinds,i in indices.items()}
    def selected(tolerance,group):
        if not supported or tolerance not in (30,40,55):
            return read(tolerance).get(group)
        i=indices.get(group)
        if i is None:return None
        winner,best=ownership()
        return (winner==i)&(best<=tolerance)
    def counts():
        if not supported:
            return [(int(m.sum()),k) for k,m in read(40).items()]
        winner,best=ownership()
        # Count ownership directly; no need to allocate every group mask
        # simply to select one group. Unassigned pixels never qualify.
        totals=np.bincount(winner[best<=40],minlength=len(indices))
        return [(int(totals[i]),k) for k,i in indices.items()]
    read.selected=selected
    read.counts=counts
    return read


def row_palette_mask(reader,tolerance,group):
    """One requested OCR mask, preserving legacy callable-reader parity."""
    selected=getattr(reader,'selected',None)
    return selected(tolerance,group) if selected is not None else reader(tolerance).get(group)


@lru_cache(maxsize=32)
def _ownership_plan(colours):
    """Cache immutable palette geometry, never image data."""
    plan=[]
    for colour in colours:
        target=tuple(int(colour[i:i+2],16) for i in (1,3,5))
        hi=max(range(3),key=target.__getitem__);lo=min(range(3),key=target.__getitem__)
        chroma=target[hi]-target[lo]
        plan.append((target,max(100,int(target[hi]*.68)) if target[hi]>=100 else None,
                     (hi,lo,max(12,int(chroma*.42))) if chroma>=30 else None))
    return tuple(plan)


def _reference_masks(rgb,colours,tolerance=40):
    """Original generic matcher, retained for unusual input and parity checks."""
    groups=palette_groups(colours)
    pixels=np.asarray(rgb,dtype=np.int16)
    distances=[]; matches=[]
    for colour in groups:
        target=np.array([int(colour[i:i+2],16) for i in (1,3,5)],dtype=np.int16)
        diff=np.abs(pixels-target)
        distance=diff.max(axis=-1)
        chroma=target.max()-target.min()
        # Avoid dim backgrounds masquerading as light text; tolerate antialiasing
        # and the client renderer's slightly altered colours.
        close=(distance<=tolerance)
        if target.max()>=100:close &= pixels.max(axis=-1)>=max(100,int(target.max()*.68))
        if chroma>=30:
            hi=int(target.argmax());lo=int(target.argmin())
            close &= pixels[...,hi]-pixels[...,lo]>=max(12,int(chroma*.42))
        distances.append(np.where(close,distance,32767));matches.append(close)
    best=np.argmin(np.stack(distances),axis=0)
    return {groups[colour]:matches[i]&(best==i) for i,colour in enumerate(groups)}

def palette_cache_summary():
    """Bounded static palette-plan counters; no colours or pixels exported."""
    result={}
    for name,cache in (('ownership',_ownership_plan),('union',_union_plan),('union_byte',_union_byte_plan)):
        info=cache.cache_info()
        result[name]=dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)
    return result


def row_group(rgb,colours,*,_masks_for=None):
    direct=getattr(_masks_for,'counts',None)
    if direct is not None:
        counts=sorted(direct(),reverse=True)
    else:
        masks=pixel_masks(rgb,colours) if _masks_for is None else _masks_for(40)
        counts=sorted(((int(m.sum()),k) for k,m in masks.items()),reverse=True)
    if not counts or counts[0][0]<20 or (len(counts)>1 and counts[0][0]<2*counts[1][0]):return ()
    return counts[0][1]

@lru_cache(maxsize=32)
def _union_plan(colours,tolerance):
    """Cache only palette thresholds, never frame pixels."""
    result=[]
    for colour in colours:
        target=tuple(int(colour[i:i+2],16) for i in (1,3,5))
        hi=max(range(3),key=target.__getitem__);lo=min(range(3),key=target.__getitem__)
        bright=max(100,int(target[hi]*.68));chroma=target[hi]-target[lo]
        checks=[]
        for i,value in enumerate(target):
            if value-tolerance>0:checks.append((i,True,value-tolerance))
            if value+tolerance<255:checks.append((i,False,value+tolerance))
        minimum=max(12,int(chroma*.42))
        result.append((tuple(checks),
                       bright if target[hi]>=100 and target[hi]-tolerance<bright else None,
                       (hi,lo,minimum) if chroma>=30 and chroma-2*tolerance<minimum else None))
    return tuple(result)


@lru_cache(maxsize=32)
def _union_byte_plan(colours,tolerance):
    """Three 256-byte channel tables; no image data or approximate matching.

    Each bit represents one unique configured colour. The intersection
    identifies exact channel-range candidates. Remaining brightness and
    chroma predicates still apply to the particular colour, not the union.
    """
    values=np.arange(256,dtype=np.int16)
    table=np.zeros((3,256),np.uint8)
    unconditional=0;residual=[]
    for i,(colour,(_,bright,chroma)) in enumerate(zip(colours,_union_plan(colours,tolerance))):
        bit=1<<i
        target=tuple(int(colour[j:j+2],16) for j in (1,3,5))
        for channel,value in enumerate(target):
            table[channel,np.abs(values-value)<=tolerance] |= bit
        if bright is None and chroma is None:unconditional |= bit
        else:residual.append((bit,bright,chroma))
    table.flags.writeable=False
    return table,unconditional,tuple(residual)


def _byte_palette_union(rgb,plan):
    table,unconditional,residual=plan
    channels=tuple(np.moveaxis(rgb,-1,0))
    candidates=table[0,channels[0]]
    candidates &= table[1,channels[1]]
    candidates &= table[2,channels[2]]
    result=(candidates&unconditional)!=0
    for bit,bright,chroma in residual:
        close=(candidates&bit)!=0
        if not close.any():continue
        if bright is not None:close &= (channels[0]>=bright)|(channels[1]>=bright)|(channels[2]>=bright)
        if chroma is not None:
            hi,lo,minimum=chroma
            close &= np.subtract(channels[hi],channels[lo],dtype=np.int16)>=minimum
        result |= close
    return result


def palette_union(rgb,colours,tolerance=40):
    """Exact palette union; reuse shared channel comparisons within a frame.

    Capture overlap needs membership, not nearest-colour ownership. The
    per-frame comparison cache never retains pixel data between captures.
    """
    rgb=np.asarray(rgb)
    if rgb.dtype!=np.uint8 or rgb.ndim!=3 or rgb.shape[2]!=3 or not colours or not 0<=tolerance<=255:
        return np.logical_or.reduce(list(pixel_masks(rgb,colours,tolerance).values()))
    unique=tuple(dict.fromkeys(colours.values()))
    # Use the compact lookup only for the normal configured palette and
    # ordinary integer capture tolerances. Single-colour and larger or
    # unusual palettes retain the established comparison implementation.
    if 2<=len(unique)<=8 and type(tolerance) is int and tolerance in (22,25,30,40,55):
        return _byte_palette_union(rgb,_union_byte_plan(unique,tolerance))
    channels=tuple(np.moveaxis(rgb,-1,0))
    result=np.zeros(rgb.shape[:2],dtype=bool);cache={}
    for checks,bright,chroma in _union_plan(unique,tolerance):
        close=None
        for key in checks:
            mask=cache.get(key)
            if mask is None:
                i,lower,limit=key
                mask=cache[key]=channels[i]>=limit if lower else channels[i]<=limit
            if close is None:close=mask.copy()
            else:close &= mask
        if close is None:close=np.ones(rgb.shape[:2],dtype=bool)
        if bright is not None:close &= (channels[0]>=bright)|(channels[1]>=bright)|(channels[2]>=bright)
        if chroma is not None:
            hi,lo,minimum=chroma
            close &= np.subtract(channels[hi],channels[lo],dtype=np.int16)>=minimum
        result |= close
    return result


def styled_rows(rgb,pitch,colours,tolerance=40):
    m=palette_union(rgb,colours,tolerance)
    n=len(m)//pitch
    return m[:n*pitch].reshape(n,pitch,m.shape[1])


def line_centres(mask,pitch):
    profile=mask.sum(axis=1)
    active=np.flatnonzero(profile>=max(5,round(mask.shape[1]*.012)))
    bands=np.split(active,np.where(np.diff(active)>2)[0]+1)
    return np.array([(x[0]+x[-1])/2 for x in bands if len(x)>=3 and x[-1]-x[0]<max(15,pitch)])

def fit_lattice(centres,pitch):
    if len(centres)<3:return None
    candidates=[]
    # Pairwise centre offsets are invariant across candidate pitches.
    offsets=centres[:,None]-centres[None,:]
    for p in range(max(10,pitch-4),min(40,pitch+4)+1):
        distances=np.abs(((offsets+p/2)%p)-p/2)
        scores=(distances<=1.5).sum(axis=0)
        j=int(np.argmax(scores));inliers=distances[:,j]<=1.5
        fit=centres[inliers]
        if len(fit)<3 or len(fit)/len(centres)<.8 or np.ptp(fit)<(2*p-2 if len(fit)==3 else 3*p-2):continue
        if not np.any(np.abs(np.diff(fit)-p)<=2):continue
        if len(fit)==3 and max(distances[inliers,j])>1:continue
        err=float(distances[inliers,j].mean())
        candidates.append((len(fit),-err,-abs(p-pitch),p,fit))
    if not candidates:return None
    _,_,_,actual,fit=max(candidates,key=lambda x:x[:3])
    phase=int(round((np.median(fit-np.round((fit-fit[0])/actual)*actual)-actual/2)%actual))%actual
    return actual,phase,True

def sparse_phase(centres,pitch):
    # A single bright line can establish the vertical phase, but not pitch.
    # Keep the configured pitch until independent rows establish spacing.
    if len(centres)==0:return pitch,0,False
    distances=np.abs(((centres-centres[-1]+pitch/2)%pitch)-pitch/2)
    fit=centres[distances<=1.5]
    if len(fit)!=len(centres):return pitch,0,False
    mid=np.median(fit-np.round((fit-fit[-1])/pitch)*pitch)
    return pitch,int(round((mid-pitch/2)%pitch))%pitch,False

def bright_owner_mask(rgb,colours,bright):
    """Select saturated anchor owners without allocating every owner mask."""
    image=np.asarray(rgb);groups=palette_groups(colours)
    if (image.dtype==np.uint8 and image.ndim==3 and image.shape[-1]==3
            and 1<len(groups)<=255):
        winner,_=_pixel_ownership(image,groups,30)
        selected=np.zeros(256,dtype=bool)
        for i,kinds in enumerate(groups.values()):
            selected[i]=kinds in bright
        return selected[winner]
    masks=pixel_masks(rgb,colours,tolerance=30)
    anchors=np.zeros(image.shape[:2],dtype=bool)
    for kinds in bright:anchors |= masks[kinds]
    return anchors


def row_alignment(rgb,pitch,colours):
    """Infer line geometry from coloured text, or tightly matched full palette.

    Ordinary beige messages provide important anchors when XP and loot are
    sparse. A strict palette mask and periodic fit reject most terrain noise.
    """
    palette=palette_groups(colours)
    bright=[]
    for hexcolour,kinds in palette.items():
        colour=[int(hexcolour[i:i+2],16) for i in (1,3,5)]
        if max(colour)-min(colour)>=120:bright.append(kinds)
    if not palette:
        pixel_masks(rgb,colours,tolerance=30)  # preserve invalid-palette failure
    if bright and len(bright)==len(palette):
        # Every owner is an anchor; their union has identical membership.
        centres=line_centres(palette_union(rgb,colours,tolerance=30),pitch)
    elif bright:
        # Mixed palettes still require nearest-colour ownership, including
        # non-anchor competitors. A union of bright colours alone is unsafe.
        anchors=bright_owner_mask(rgb,colours,bright)
        centres=line_centres(anchors,pitch)
    else:
        # No saturated configured colours: the first fit cannot succeed.
        centres=np.empty(0,dtype=float)
    result=fit_lattice(centres,pitch)
    if result:return result
    # Only membership matters for this fallback, not nearest-colour ownership.
    full=palette_union(rgb,colours,tolerance=22)
    all_centres=line_centres(full,pitch)
    result=fit_lattice(all_centres,pitch)
    if result:
        # Require consistency with any independently visible bright lines.
        p,phase,_=result
        if not len(centres) or np.mean(np.abs(((centres-phase-p/2+p/2)%p)-p/2)<=3)>=.8:return result
    return sparse_phase(centres,pitch)

def row_bounds(height,pitch,phase):
    start=phase if phase<=pitch//2 else phase-pitch
    # Never round up: a partial bottom row cannot be recognised reliably.
    count=max(0,(height-start)//pitch)
    return start,start+count*pitch

def stabilize_alignment(previous,measured,rgb,old_rgb,colours,*,exact_reassigned=False):
    """Retain a confirmed phase for harmless one-pixel estimator jitter.

    Never suppress pitch changes, row-count changes, newly clipped text,
    or a boundary moving across visible palette ink in either frame.
    The live native opt-in checks exactly the one reassigned scanline
    at each boundary, at the broader clipping palette tolerance.
    """
    if (previous is None or not previous[2] or not measured[2]
            or previous[0]!=measured[0] or old_rgb is None
            or old_rgb.shape!=rgb.shape or not colours):
        return measured
    pitch=measured[0]
    a,b=row_bounds(len(rgb),pitch,previous[1])
    c,d=row_bounds(len(rgb),pitch,measured[1])
    if abs(a-c)!=1 or abs(b-d)!=1 or b-a!=d-c:return measured
    # Only pixels reassigned between bands matter. The legacy path
    # retains its wider boundary guard. The native opt-in also checks
    # both lattices for clipping in both images before retaining phase.
    if exact_reassigned:
        for frame in (rgb,old_rgb):
            if (bottom_clipped(frame,pitch,previous[1],colours)
                    or bottom_clipped(frame,pitch,measured[1],colours)):
                return measured
    for edge in range(min(a,c),min(b,d)+1,pitch):
        lo=max(0,edge if exact_reassigned else edge-1)
        hi=min(len(rgb),edge+1 if exact_reassigned else edge+2)
        if lo>=hi:continue
        for frame in (rgb,old_rgb):
            if palette_union(frame[lo:hi],colours,tolerance=30 if exact_reassigned else 25).any():return measured
    return previous


def bottom_clipped(rgb,pitch,phase,colours):
    """Warn if the selected region ends amid a palette-matched text band."""
    _,end=row_bounds(len(rgb),pitch,phase)
    if end>=len(rgb):return False
    tail=rgb[max(end,len(rgb)-2):]
    if not len(tail):return False
    masks=pixel_masks(tail,colours,tolerance=30)
    return any(int(m.sum())>=5 for m in masks.values())

def aligned_rows(rgb,pitch,phase,colours):
    """Return aligned rows; exclude the incomplete bottom row entirely.

    A small top pad preserves the existing overlap reference. Only trailing
    complete rows are queued (overlap always retains at least two rows).
    The excluded bottom message can enter a complete row on the next scroll.
    """
    rows=aligned_rgb_rows(rgb,pitch,phase)
    cropped=rows.reshape(len(rows)*pitch,rgb.shape[1],3)
    return styled_rows(cropped,pitch,colours,tolerance=25),rows


def aligned_rgb_rows(rgb,pitch,phase):
    """Same complete physical rows and top padding as aligned_rows."""
    start,end=row_bounds(len(rgb),pitch,phase)
    cropped=rgb[max(0,start):end]
    if start<0:cropped=np.pad(cropped,((-start,0),(0,0),(0,0)))
    n=len(cropped)//pitch
    return cropped[:n*pitch].reshape(n,pitch,rgb.shape[1],3)


def aligned_rows_reusing_baseline(rgb,pitch,phase,colours,old_rgb,old,old_context):
    """Reuse only the exact committed RGB frame, lattice and ordered palette.

    No hash, tolerance or inferred text equality. Masks remain capture-owned;
    callers must never modify them in place. The caller still runs alignment,
    clipping, overlap and the current capture revision checks independently.
    """
    context=(pitch,phase,tuple(colours.items()))
    if (old is not None and old_rgb is not None and old_context==context
            and old_rgb.shape==rgb.shape and old_rgb.dtype==rgb.dtype
            and np.array_equal(old_rgb,rgb)):
        return old,aligned_rgb_rows(old_rgb,pitch,phase),context,True
    masks,rows=aligned_rows(rgb,pitch,phase,colours)
    return masks,rows,context,False


def fit_chat_panel(rgb,pitch,colours):
    """Find the bottom of the visible chat lattice within a user-drawn panel.

    Return a crop local to rgb, measured pitch and band count, or None.
    Preserve width and top for future longer messages and initially empty
    rows. Only trim a positively identified bottom margin.
    """
    if rgb.ndim!=3 or rgb.shape[2]!=3 or rgb.shape[1]<100 or not 10<=pitch<=40:return None
    h,w=rgb.shape[:2]
    if h<3*pitch:return None
    # Use the same palette tolerance as live alignment. Ignore tiny
    # isolated controls, but retain beige status text as lattice anchors.
    mask=palette_union(rgb,colours,tolerance=30)
    bands=[]
    ys=np.flatnonzero(mask.sum(1)>=max(5,round(w*.012)))
    for group in np.split(ys,np.where(np.diff(ys)>2)[0]+1):
        if not len(group):continue
        a,b=int(group[0]),int(group[-1])+1
        if b-a<5:continue
        sub=mask[a:b];xs=np.flatnonzero(sub.sum(0)>=3)
        if not len(xs) or xs[-1]-xs[0]<35 or sub.sum()<60:continue
        bands.append((a,b,int(xs[min(4,len(xs)-1)])))
    if len(bands)<3:return None
    # Use the fifth populated column rather than the first to tolerate
    # a few stray scrollbar pixels. Reject inconsistent left edges.
    left=int(np.median([x for _,_,x in bands]))
    if any(abs(x-left)>18 for _,_,x in bands):return None
    centres=np.array([(a+b-1)/2 for a,b,_ in bands])
    measured=fit_lattice(centres,pitch)
    if measured is None:return None
    actual,phase,_=measured
    if any(abs(((c-phase)%actual)-actual/2)>2.5 for c in centres):return None
    if any(b-a>actual-3 for a,b,_ in bands):return None
    if np.any(np.diff(centres)>actual*1.5):return None
    # A large blank tail can mean the selected region includes another
    # panel, or a sparse/partially populated chat. Do not guess its floor.
    if h-bands[-1][1]>2*actual:return None
    # Derive the last complete slot boundary using the live aligner's
    # phase. Three spare pixels tolerate small changes without a blank row.
    p,phase,confident=row_alignment(rgb,pitch,colours)
    if not confident or p!=actual:return None
    last=bands[-1][1]
    end=phase+int(np.ceil((last-phase)/p))*p
    if end-last>p//2 or end+3>h or end<3*p:return None
    bottom=end+3
    if row_alignment(rgb[:bottom],pitch,colours)[:2]!=(p,phase):return None
    return dict(left=0,top=0,width=w,height=bottom),p,len(bands)
