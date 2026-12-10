"""Offline palette witness for the reviewed 160x45 target bar.

Bounds come only from visible frames 262..281. A red prefix, dark track,
or change in the rendered bar is not numeric HP, identity or death proof.
"""
import numpy as np
from target_bar_audit import inspect_red_geometry
from target_icon_witness import inspect as inspect_icons

TRACK_COLUMNS=150
FILLED_LOW=((141,72,70),(121,28,25),(151,32,29),(118,39,31))
FILLED_HIGH=((142,74,71),(121,28,25),(152,33,29),(198,51,37))
EMPTY_LOW=((61,48,47),(48,29,27),(56,33,30),(51,31,26))
EMPTY_HIGH=((67,57,55),(54,36,33),(62,39,36),(72,45,40))


def _within(pixels,low,high):
    return bool(((pixels>=np.asarray(low,np.uint8)[:,None,:]) &
                 (pixels<=np.asarray(high,np.uint8)[:,None,:])).all())


def inspect_track(frame,region):
    """Require positive icon presence and independent red geometry first."""
    presence=inspect_icons(frame,region)
    def result(status,reason,columns=None,prefix=None):
        return dict(status=status,reason=reason,columns=columns,prefix_columns=prefix)
    if presence['state']!='target':return result('unknown',presence['reason'])
    red=inspect_red_geometry(frame,region)
    if red['status'] not in ('anchored_red_witness','no_red_witness'):
        return result('unknown',red['status'])
    n=red.get('columns',0)
    track=frame[27:31,6:156]
    if n and not _within(track[:,:n],FILLED_LOW,FILLED_HIGH):
        return result('unknown','filled_palette')
    if not _within(track[:,n:],EMPTY_LOW,EMPTY_HIGH):
        return result('red_prefix_only' if n else 'unknown','empty_palette',prefix=n or None)
    return result('filled_track' if n else 'empty_track','palette_witness',n,n or None)


def training_bounds(frames):
    """Reproduce fixed bounds from explicit positive training frames only."""
    filled=[];empty=[]
    for frame,region in frames:
        if inspect_icons(frame,region)['state']!='target':raise ValueError('Missing training icon witness')
        red=inspect_red_geometry(frame,region)
        if red['status'] not in ('anchored_red_witness','no_red_witness'):
            raise ValueError('Invalid training bar geometry')
        n=red.get('columns',0);track=frame[27:31,6:156]
        if n:filled.append(track[:,:n])
        if n<TRACK_COLUMNS:empty.append(track[:,n:])
    if not filled or not empty:raise ValueError('Both training palettes required')
    def bounds(parts):
        pixels=np.concatenate(parts,axis=1)
        return tuple(tuple(tuple(map(int,row)) for row in x) for x in (pixels.min(1),pixels.max(1)))
    return (*bounds(filled),*bounds(empty))
