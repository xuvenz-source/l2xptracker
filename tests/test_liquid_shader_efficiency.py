"""Exact pixel parity with the published 0.63.40 liquid shader."""
import unittest
import numpy as np
from PIL import Image
from ornate_globe import art_layers,liquid_layer

def previous_liquid_layer(kind,d,steps):
    # Cached supersampled background, independent of numerical text.
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    if steps==0:
        # Empty glass needs only the small reflection patch. Keep the rest
        # of the already byte-valued background out of floating-point work.
        rgb=base.copy()
        reflected=gloss>0
        colour=base[reflected].astype(np.float32)
        rgb[reflected]=np.clip(colour+(255-colour)*gloss[reflected,None],0,255).astype(np.uint8)
        return Image.fromarray(np.dstack((rgb,alpha)),'RGBA')
    # Keep unchanged metal/glass pixels in the original uint8 image.
    # The previous float32 assignment was a precision boundary; preserve
    # it before edge and reflection calculations, then quantize only once.
    rgb=base.copy()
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
        depth=np.broadcast_to(depth[:,None],liquid.shape)[liquid]
        hotspot=np.exp(-(np.broadcast_to(horizontal[None,:],liquid.shape)[liquid]
                         +np.broadcast_to(vertical[:,None],liquid.shape)[liquid]))
        lr=r[liquid]
        if kind=='hp':top=np.array((173,24,31));bottom=np.array((65,8,16));highlight=np.array((95,66,51))
        else:top=np.array((25,88,179));bottom=np.array((5,19,68));highlight=np.array((81,146,120))
        colour=top+(bottom-top)*depth[...,None]+hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(lr/.784)**2,.75,1.04)[...,None]
        colour=colour.astype(np.float32)
        if steps<100:
            edge=(liquid & (y<surface+wave+.012))[liquid]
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
    return Image.fromarray(np.dstack((rgb,alpha)),'RGBA')

class LiquidShaderEfficiencyTests(unittest.TestCase):
    def test_all_fill_steps_and_both_colours_at_small_diameter(self):
        for kind in ('hp','mp'):
            for steps in (None,*range(101)):
                with self.subTest(kind=kind,steps=steps):
                    expected=previous_liquid_layer(kind,80,steps)
                    actual=liquid_layer.__wrapped__(kind,80,steps)
                    self.assertEqual(actual.mode,'RGBA')
                    self.assertEqual(actual.size,expected.size)
                    self.assertEqual(actual.tobytes(),expected.tobytes())

    def test_larger_odd_and_even_sizes_preserve_liquid_and_reflection_pixels(self):
        for diameter in (83,120,240):
            for kind in ('hp','mp'):
                for steps in (None,0,1,9,31,50,89,99,100):
                    with self.subTest(diameter=diameter,kind=kind,steps=steps):
                        expected=previous_liquid_layer(kind,diameter,steps)
                        actual=liquid_layer.__wrapped__(kind,diameter,steps)
                        self.assertEqual(actual.tobytes(),expected.tobytes())

    def test_liquid_render_does_not_mutate_shared_art(self):
        layers=art_layers(120)
        before=tuple(a.tobytes() for a in layers)
        for kind in ('hp','mp'):
            for steps in (None,0,31,89,100):
                liquid_layer.__wrapped__(kind,120,steps)
        self.assertEqual(tuple(a.tobytes() for a in layers),before)
