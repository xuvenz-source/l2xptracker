"""Supersampled original glass globe art, shared by the HUD and settings preview."""
import os
from pathlib import Path
from functools import lru_cache
from collections import OrderedDict
from weakref import ref
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from vital_globes import fill_steps

SS=3
# Windows benchmark: both resources benefited through 31%, while 50%
# was mixed. Keep the sparse path to the demonstrated low-fill range.
INDEXED_FILL_MAX=31

def text_lines(value):
    # Both mode has a large percentage, with the exact value below.
    value=str(value)
    if ' - ' in value:
        exact,percent=value.split(' - ',1)
        return (percent,exact.replace('/',' / '))
    return (value.replace('/',' / '),)

# Two independently sized live globes plus one recent resize. Settings
# preview uses the configured diameters, not a separate rendering size.
@lru_cache(maxsize=3)
def art_layers(d):
    n=d*SS
    axis=(np.arange(n,dtype=np.float32)+.5)*2/n-1
    # Coordinates are immutable broadcast views of one scanline, not two
    # retained n-by-n float arrays. Downstream arithmetic is unchanged.
    x=np.broadcast_to(axis[None,:],(n,n))
    y=np.broadcast_to(axis[:,None],(n,n))
    r=np.sqrt(x*x+y*y)
    # Directional metal gradient plus concentric bevels.
    light=np.clip(.52-.32*x-.38*y,0,1)
    def shade(a,b,t):
        return np.asarray(a,dtype=np.float32)+t[...,None]*(np.asarray(b,dtype=np.float32)-a)
    # The metal array has no other consumers; shade directly into the
    # working RGB image instead of retaining an identical full-size copy.
    rgb=shade((72,61,42),(185,161,109),light)
    for radius,col in ((.884,(18,18,22)),(.849,(118,99,69)),(.836,(10,11,14)),(.797,(69,57,48))):
        rgb[r<radius]=col
    cavity=r<.784
    # Shade only glass pixels that will be used. Preserve the float32
    # arithmetic and final byte conversion for every selected pixel.
    vignette=np.clip(1-r[cavity]/.82,0,1)
    rgb[cavity]=shade((12,13,16),(38,42,50),vignette)
    alpha=np.where(r<=.925,255,0).astype(np.uint8)
    # Top and bottom diamond-shaped bronze finials, like the reference.
    diamond=(np.abs(x)/.151+np.abs(np.abs(y)-.885)/.105<=1)
    diamond_inner=(np.abs(x)/.126+np.abs(np.abs(y)-.885)/.082<=1)
    finial=diamond & (np.abs(y)>=.862)
    rgb[finial]=(176,153,104)
    rgb[diamond_inner & finial]=(62,53,38)
    alpha[finial]=255
    # Elliptical glass reflection, tilted upward to the right.
    xx=x+.26;yy=y+.43
    u=.82*xx-.57*yy;v=.57*xx+.82*yy
    gloss=np.clip(1-((u/.31)**2+(v/.135)**2),0,1)**.35*.15
    gloss*=cavity
    return x,y,r,rgb.astype(np.uint8),alpha,cavity,gloss

@lru_cache(maxsize=48)
def font_at(size):
    root=Path(os.environ.get('WINDIR',r'C:\Windows'))/'Fonts'
    for path in (root/'segoeui.ttf', 'DejaVuSans.ttf'):
        try:return ImageFont.truetype(str(path),size)
        except OSError:pass
    try:return ImageFont.load_default(size=size)
    except TypeError:return ImageFont.load_default()

TEXT_BOUNDS_LIMIT=128
_text_bounds=OrderedDict()

def text_bounds(draw,text,font,stroke):
    """Bound exact text metrics; retain neither images nor evicted fonts."""
    mode=draw.fontmode
    if type(mode) is not str or len(text)>64:
        return draw.textbbox((0,0),text,font=font,stroke_width=stroke)
    try:
        key=(ref(font),mode,text,stroke)
        hash(key)
    except TypeError:
        return draw.textbbox((0,0),text,font=font,stroke_width=stroke)
    if key in _text_bounds:
        _text_bounds.move_to_end(key)
        return _text_bounds[key]
    box=draw.textbbox((0,0),text,font=font,stroke_width=stroke)
    _text_bounds[key]=box
    if len(_text_bounds)>TEXT_BOUNDS_LIMIT:_text_bounds.popitem(last=False)
    return box

def centered(draw,text,n,y,size,maximum,stroke):
    font=font_at(max(8,size))
    box=text_bounds(draw,text,font,stroke)
    while size>8 and box[2]>maximum:
        size-=1;font=font_at(size)
        box=text_bounds(draw,text,font,stroke)
    draw.text(((n-(box[2]-box[0]))/2-box[0],y-(box[3]-box[1])/2-box[1]),text,font=font,fill=(250,247,242,255),stroke_width=stroke,stroke_fill=(11,10,14,255))

@lru_cache(maxsize=3)
def glass_reflection(d):
    """Sparse, byte-exact static reflection, independent of fill and text.

    Retain only the positive-gloss coordinates and final RGB bytes.
    Liquid shading replaces these pixels where the resource overlaps.
    """
    _,_,_,base,_,_,gloss=art_layers(d)
    rows,cols=np.nonzero(gloss>0)
    colour=base[rows,cols].astype(np.float32)
    patch=np.clip(colour+(255-colour)*gloss[rows,cols,None],0,255).astype(np.uint8)
    # Supersampled dimensions are bounded to 720 pixels; uint16 indices
    # keep the sparse cache small without retaining a full boolean grid.
    rows=rows.astype(np.uint16);cols=cols.astype(np.uint16)
    for array in (rows,cols,patch):array.flags.writeable=False
    return rows,cols,patch


@lru_cache(maxsize=3)
def liquid_scanlines(d):
    """Small immutable fill-independent shading terms for each diameter."""
    x,y,*_=art_layers(d)
    depth=np.clip((y[:,0]+.784)/1.568,0,1)**1.4
    horizontal=((x[0]+.28)/.40)**2
    # Only scanlines (not an extra supersampled frame) are retained.
    hp=np.array((173,24,31))+(np.array((65,8,16))-np.array((173,24,31)))*depth[:,None]
    mp=np.array((25,88,179))+(np.array((5,19,68))-np.array((25,88,179)))*depth[:,None]
    for array in (horizontal,hp,mp):array.flags.writeable=False
    return horizontal,hp,mp


@lru_cache(maxsize=3)
def liquid_wave_scanline(d):
    """Unscaled surface wave, immutable and shared between both resources."""
    x,*_=art_layers(d)
    wave=.045*np.sin((x[0]+.15)*3.8)
    wave.flags.writeable=False
    return wave


@lru_cache(maxsize=8)
def liquid_layer(kind,d,steps):
    # Cached supersampled background, independent of numerical text.
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    # Allocate the final RGBA array once. The RGB view replaces the old
    # full-size RGB copy followed by a second RGB+alpha stack allocation.
    rgba=np.empty((*base.shape[:2],4),dtype=np.uint8)
    rgb=rgba[:,:,:3];rgb[:]=base;rgba[:,:,3]=alpha
    rows,cols,patch=glass_reflection(d)
    rgb[rows,cols]=patch
    if steps==0:
        return Image.fromarray(rgba,'RGBA')
    # Keep unchanged metal/glass pixels in the original uint8 image.
    # The previous float32 assignment was a precision boundary; preserve
    # it before edge and reflection calculations, then quantize only once.
    # Small/medium fills reuse one set of sparse coordinates rather than
    # repeatedly scanning the full boolean grid. Large fills keep the
    # previous mask path to avoid retaining large coordinate arrays.
    coordinates=None
    if steps is None:
        liquid=cavity
        colour=(base[liquid].astype(np.float32)*.77+np.array((13,13,15))).astype(np.float32)
    elif steps>0:
        # Fill height is proportional to the measured fraction, not guessed
        # from text. At full and empty the wave never leaves a false gap.
        surface=.784-1.568*steps/100
        # The horizontal wave is identical on every row. Broadcast one
        # scanline rather than evaluating sine across the supersampled grid.
        if steps<100:
            wave=liquid_wave_scanline(d)*min(1,steps/10,(100-steps)/10)
            liquid=cavity & (y>=surface+wave)
        else:
            # A full globe has no surface edge or wave.
            liquid=cavity
        # Shade only the pixels that will actually be copied into the
        # liquid. Keep the original arithmetic order and precision, but
        # avoid allocating full-image RGB float arrays for empty glass.
        # The horizontal hotspot term and vertical depth/hotspot terms
        # depend on just one coordinate. Evaluate their original float32
        # arithmetic on scanlines, then gather only the filled pixels.
        # Keep exp of the summed terms (not a product of exponentials).
        # This preserves the rounding order of the previous shader.
        horizontal,hp_gradient,mp_gradient=liquid_scanlines(d)
        vertical=((y[:,0]-surface-.13)/.35)**2
        if steps<=INDEXED_FILL_MAX:
            coordinates=np.nonzero(liquid)
            rr,cc=coordinates
            hotspot=np.exp(-(horizontal[cc]+vertical[rr]))
            lr=r[coordinates]
        else:
            hotspot=np.exp(-(np.broadcast_to(horizontal[None,:],liquid.shape)[liquid]
                             +np.broadcast_to(vertical[:,None],liquid.shape)[liquid]))
            lr=r[liquid]
        if kind=='hp':gradient=hp_gradient;highlight=np.array((95,66,51))
        else:gradient=mp_gradient;highlight=np.array((81,146,120))
        # Gather only the liquid pixels from the cached exact gradient;
        # the per-fill hotspot and original precision remain unchanged.
        colour=gradient[rr] if coordinates is not None else np.broadcast_to(gradient[:,None,:],(*liquid.shape,3))[liquid]
        colour+=hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(lr/.784)**2,.75,1.04)[...,None]
        colour=colour.astype(np.float32)
        if steps<100:
            edge=(y[:,0][rr]<(surface+wave+.012)[cc]) if coordinates is not None else (y<surface+wave+.012)[liquid]
            colour[edge]=colour[edge]*.82+np.array((30,25,23))
    else:
        raise ValueError('Invalid fill steps')
    # Reflection overlaps some liquid pixels. Blend there before converting
    # to bytes, then blend the remaining reflection over the original base.
    selection=coordinates if coordinates is not None else liquid
    weights=gloss[selection]
    selected=weights>0
    patch=colour[selected]
    colour[selected]=patch+(255-patch)*weights[selected,None]
    np.clip(colour,0,255,out=colour)
    rgb[selection]=colour.astype(np.uint8)
    # The static reflection is already present outside the liquid. The
    # shaded liquid assignment above overwrites the overlapping pixels.
    return Image.fromarray(rgba,'RGBA')

@lru_cache(maxsize=24)
def _render(kind,d,steps,value):
    im=liquid_layer(kind,d,steps).copy()
    draw=ImageDraw.Draw(im);n=d*SS
    lines=text_lines(value)
    if len(lines)==2:
        centered(draw,lines[0],n,n*.465,round(n*.144),n*.69,max(1,n//240))
        centered(draw,lines[1],n,n*.625,round(n*.078),n*.66,max(1,n//360))
    else:
        centered(draw,lines[0],n,n*.50,round(n*(.144 if '%' in lines[0] else .11)),n*.70,max(1,n//240))
    return im.resize((d,d),Image.Resampling.LANCZOS)

def render_globe(kind,d,fraction,value):
    if kind not in ('hp','mp') or type(d) is not int or not 80<=d<=240:raise ValueError('Invalid globe dimensions or resource')
    # The cached image is read-only by convention; callers copy before edits.
    steps=fill_steps(fraction)
    # Empty and unavailable glass is colour-independent, including text.
    # Share one cached image instead of retaining duplicate HP/MP art.
    return _render('hp' if steps in (None,0) else kind,d,steps,str(value))

def cache_summary():
    """Counters only; never retain extra images or expose displayed values."""
    result={}
    for name,cache in (('art',art_layers),('liquid',liquid_layer),('rendered',_render),('font',font_at)):
        info=cache.cache_info()
        result[name]=dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)
    return result


def premultiplied_bgra(image):
    # Native globe renders are already RGBA. Avoid a redundant PIL copy,
    # keep the source and destination at 8 bits, and use a single 16-bit
    # RGB work array for exact premultiplication (255*255+127 fits).
    rgba=np.asarray(image if image.mode=='RGBA' else image.convert('RGBA'),dtype=np.uint8)
    a=rgba[:,:,3:4]
    rgb=np.multiply(rgba[:,:,:3][:,:,::-1],a,dtype=np.uint16)
    rgb+=127
    rgb//=255
    bgra=np.empty_like(rgba)
    bgra[:,:,:3]=rgb
    bgra[:,:,3:4]=a
    return bgra.tobytes()


MOVE_BAR_HEIGHT=26

@lru_cache(maxsize=4)
def _move_bar_layer(w,kind):
    """Only the static toolbar; never retain the live value or globe."""
    canvas=Image.new('RGBA',(w,MOVE_BAR_HEIGHT))
    draw=ImageDraw.Draw(canvas)
    draw.rounded_rectangle((0,0,w-1,MOVE_BAR_HEIGHT-3),radius=4,fill=(25,24,28,255),outline=(154,132,89,255))
    draw.line((w-26,3,w-26,MOVE_BAR_HEIGHT-6),fill=(105,88,59,255))
    # Grip and label; no dependency on emoji or icon fonts.
    for y in (7,11,15):
        draw.line((5,y,10,y),fill=(183,161,119,255),width=1)
    draw.text((14,12),kind.upper() if w<105 else kind.upper()+' MOVE',font=font_at(9 if w<105 else 11),fill=(237,218,180,255),anchor='lm')
    x=w-13
    draw.arc((x-4,4,x+4,14),180,360,fill=(228,197,139,255),width=2)
    draw.rounded_rectangle((x-6,11,x+6,19),radius=2,fill=(228,197,139,255))
    draw.line((x,14,x,17),fill=(39,32,23,255),width=2)
    return canvas

def with_move_bar(image,kind):
    """Temporary opaque handle above the globe; lock occupies right 26 px."""
    w,h=image.size
    canvas=Image.new('RGBA',(w,h+MOVE_BAR_HEIGHT))
    canvas.paste(image,(0,MOVE_BAR_HEIGHT))
    # Paste copies pixels: the cached toolbar is never exposed or modified.
    canvas.paste(_move_bar_layer(w,kind),(0,0))
    return canvas


def liquid_wave_cache_summary():
    info=liquid_wave_scanline.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)


def liquid_scanline_cache_summary():
    info=liquid_scanlines.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)


def glass_reflection_cache_summary():
    info=glass_reflection.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)


def move_bar_cache_summary():
    """Counters for static move handles; never materialize an image."""
    info=_move_bar_layer.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)
