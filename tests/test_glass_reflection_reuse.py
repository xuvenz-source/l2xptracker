"""Byte parity against the pre-reflection-cache shader."""
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
from ornate_globe import art_layers,glass_reflection,liquid_layer,glass_reflection_cache_summary


def original_liquid_layer(kind,d,steps):
    # Cached supersampled background, independent of numerical text.
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    # Allocate the final RGBA array once. The RGB view replaces the old
    # full-size RGB copy followed by a second RGB+alpha stack allocation.
    rgba=np.empty((*base.shape[:2],4),dtype=np.uint8)
    rgb=rgba[:,:,:3];rgb[:]=base;rgba[:,:,3]=alpha
    if steps==0:
        # Empty glass needs only the small reflection patch. Keep the rest
        # of the already byte-valued background out of floating-point work.
        reflected=gloss>0
        colour=base[reflected].astype(np.float32)
        rgb[reflected]=np.clip(colour+(255-colour)*gloss[reflected,None],0,255).astype(np.uint8)
        return Image.fromarray(rgba,'RGBA')
    # Keep unchanged metal/glass pixels in the original uint8 image.
    # The previous float32 assignment was a precision boundary; preserve
    # it before edge and reflection calculations, then quantize only once.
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
            wave=.045*np.sin((x[0]+.15)*3.8)*min(1,steps/10,(100-steps)/10)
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
        depth=np.clip((y[:,0]+.784)/1.568,0,1)**1.4
        horizontal=((x[0]+.28)/.40)**2
        vertical=((y[:,0]-surface-.13)/.35)**2
        hotspot=np.exp(-(np.broadcast_to(horizontal[None,:],liquid.shape)[liquid]
                         +np.broadcast_to(vertical[:,None],liquid.shape)[liquid]))
        lr=r[liquid]
        if kind=='hp':top=np.array((173,24,31));bottom=np.array((65,8,16));highlight=np.array((95,66,51))
        else:top=np.array((25,88,179));bottom=np.array((5,19,68));highlight=np.array((81,146,120))
        # The vertical RGB gradient is the same at every x coordinate.
        # Evaluate it once per row in the original precision, gather only
        # liquid pixels, then add the original per-pixel hotspot term.
        gradient=top+(bottom-top)*depth[:,None]
        colour=np.broadcast_to(gradient[:,None,:],(*liquid.shape,3))[liquid]
        colour+=hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(lr/.784)**2,.75,1.04)[...,None]
        colour=colour.astype(np.float32)
        if steps<100:
            edge=(y<surface+wave+.012)[liquid]
            colour[edge]=colour[edge]*.82+np.array((30,25,23))
    else:
        raise ValueError('Invalid fill steps')
    # Reflection overlaps some liquid pixels. Blend there before converting
    # to bytes, then blend the remaining reflection over the original base.
    weights=gloss[liquid]
    selected=weights>0
    patch=colour[selected]
    colour[selected]=patch+(255-patch)*weights[selected,None]
    np.clip(colour,0,255,out=colour)
    rgb[liquid]=colour.astype(np.uint8)
    reflected=(gloss>0)&~liquid
    patch=base[reflected].astype(np.float32)
    rgb[reflected]=np.clip(patch+(255-patch)*gloss[reflected,None],0,255).astype(np.uint8)
    return Image.fromarray(rgba,'RGBA')


class GlassReflectionTests(unittest.TestCase):
    def test_full_shader_pixel_parity_across_fill_and_resource(self):
        liquid_layer.cache_clear();glass_reflection.cache_clear()
        self.addCleanup(liquid_layer.cache_clear)
        self.addCleanup(glass_reflection.cache_clear)
        for d in (80,137,240):
            for kind in ('hp','mp'):
                for steps in (None,0,1,13,31,53,89,99,100):
                    with self.subTest(d=d,kind=kind,steps=steps):
                        expected=original_liquid_layer(kind,d,steps)
                        actual=liquid_layer(kind,d,steps)
                        self.assertEqual(actual.mode,expected.mode)
                        self.assertEqual(actual.size,expected.size)
                        self.assertEqual(actual.tobytes(),expected.tobytes())
        info=glass_reflection_cache_summary()
        self.assertEqual(info['misses'],3)
        self.assertEqual(info['hits'],51)
        self.assertEqual(info['entries'],3)
        print('STATIC GLOBE REFLECTION BUILDS: 54 ->',info['misses'])

    def test_sparse_cache_is_bounded_and_immutable(self):
        glass_reflection.cache_clear()
        self.addCleanup(glass_reflection.cache_clear)
        for d in (80,100,120,160,240):
            rows,cols,patch=glass_reflection(d)
            self.assertEqual(rows.dtype,np.uint16)
            self.assertEqual(cols.dtype,np.uint16)
            self.assertEqual(patch.dtype,np.uint8)
            self.assertEqual(patch.shape,(len(rows),3))
            self.assertFalse(any(a.flags.writeable for a in (rows,cols,patch)))
            self.assertLess(rows.nbytes+cols.nbytes+patch.nbytes,(d*3)**2)
        self.assertEqual(glass_reflection_cache_summary()['entries'],3)
