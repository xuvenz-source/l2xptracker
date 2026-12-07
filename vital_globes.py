"""Shared globe paint geometry; no capture, OCR or native resources."""
from functools import lru_cache
from math import sqrt,isfinite

PALETTE={
    'hp':((77,36,37),(117,32,38),(161,44,47),(212,72,68)),
    'mp':((28,47,78),(23,61,124),(36,100,178),(70,155,224)),
}
RIM=(158,133,90)
EMPTY=(30,33,43)
UNKNOWN=(48,49,55)
SURFACE={'hp':(247,128,112),'mp':(128,201,255)}

def fill_steps(fraction):
    if fraction is None or not isinstance(fraction,(int,float)) or not isfinite(fraction):return None
    return max(0,min(100,round(fraction*100)))

def globe_rectangles(kind,diameter,fraction):
    return _rectangles(kind,diameter,fill_steps(fraction))

def globe_paint_rectangles(kind,diameter,fraction):
    """Same pixels as scanlines, with vertically adjacent equal spans merged."""
    return _paint_rectangles(kind,diameter,fill_steps(fraction))


@lru_cache(maxsize=128)
def _paint_rectangles(kind,d,steps):
    # Rim and interior are independent layers. Each occupies disjoint
    # scanlines within its layer; always paint the entire rim first.
    # Coalescing can never put rim paint over the inner liquid.
    # Avoid filling both LRUs for the live paint path.
    source=_scanlines(kind,d,steps)
    layers=([],[])
    for l,t,r,b,colour in source:
        layer=layers[0 if colour==RIM else 1]
        if layer:
            pl,pt,pr,pb,pc=layer[-1]
            if (pl,pr,pb,pc)==(l,r,t,colour):
                layer[-1]=(l,pt,r,b,colour)
                continue
        layer.append((l,t,r,b,colour))
    return tuple(layers[0]+layers[1])


@lru_cache(maxsize=128)
def _rectangles(kind,d,steps):
    return _scanlines(kind,d,steps)


@lru_cache(maxsize=3)
def _circle_geometry(d):
    """Immutable rim/interior spans and tonal band, independent of fill."""
    if d<12:return ()
    out=[];center=d/2;radius=center-1;inner=radius-3
    for y in range(d):
        dy=y+.5-center
        if abs(dy)>=radius:continue
        extent=sqrt(radius*radius-dy*dy)
        left=max(0,round(center-extent));right=min(d,round(center+extent))
        inside=None
        if abs(dy)<inner:
            extent=sqrt(inner*inner-dy*dy)
            l=round(center-extent);r=round(center+extent)
            if r>l:inside=(l,y,r,y+1,max(0,min(3,3-int(4*y/d))))
        out.append(((left,y,right,y+1,RIM),inside))
    return tuple(out)


def _scanlines(kind,d,steps):
    """Circle scanlines with a fixed metal rim, liquid surface and tonal bands.

    Coordinates are half-open and relative to the globe's top-left.
    None is deliberately distinguished from a verified zero fill.
    """
    if kind not in PALETTE or d<12:return ()
    out=[]
    level=d-4 if steps==0 else 4 if steps==100 else d-4-round((d-8)*(steps or 0)/100)
    for rim,inside in _circle_geometry(d):
        out.append(rim)
        if inside is None:continue
        l,y,r,b,band=inside
        if steps is None:colour=UNKNOWN
        elif steps==0 or y<level:colour=EMPTY
        elif y==level and steps<100:colour=SURFACE[kind]
        else:colour=PALETTE[kind][band]
        out.append((l,y,r,b,colour))
    return tuple(out)


def paint_cache_summary():
    """Counts of coalesced native paint geometry, not a memory estimate."""
    info=_paint_rectangles.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)

def circle_geometry_cache_summary():
    info=_circle_geometry.cache_info()
    return dict(hits=info.hits,misses=info.misses,entries=info.currsize,capacity=info.maxsize)
