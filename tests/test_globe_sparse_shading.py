"""Pixel-equivalence of sparse liquid shading with the full-grid renderer."""
import unittest
import numpy as np
from PIL import Image
from ornate_globe import art_layers,liquid_layer,premultiplied_bgra


def reference_liquid(kind,d,steps):
    # Retain the previous full-grid calculation as an independent oracle.
    x,y,r,base,alpha,cavity,gloss=art_layers(d)
    rgb=base.astype(np.float32)
    if steps is None:
        rgb[cavity]=rgb[cavity]*.77+np.array((13,13,15))
    elif steps>0:
        surface=.784-1.568*steps/100
        wave=.045*np.sin((x+.15)*3.8)*min(1,steps/10,(100-steps)/10)
        liquid=cavity & ((y>=surface+wave) if steps<100 else True)
        depth=np.clip((y+.784)/1.568,0,1)
        hotspot=np.exp(-(((x+.28)/.40)**2+((y-surface-.13)/.35)**2))
        if kind=='hp':top=np.array((173,24,31));bottom=np.array((65,8,16));highlight=np.array((95,66,51))
        else:top=np.array((25,88,179));bottom=np.array((5,19,68));highlight=np.array((81,146,120))
        colour=top+(bottom-top)*depth[...,None]**1.4+hotspot[...,None]*highlight
        colour*=np.clip(1.04-.18*(r/.784)**2,.75,1.04)[...,None]
        rgb[liquid]=colour[liquid]
        edge=liquid & (y<surface+wave+.012) & (steps<100)
        rgb[edge]=rgb[edge]*.82+np.array((30,25,23))
    rgb=rgb+(255-rgb)*gloss[...,None]
    return Image.fromarray(np.dstack((np.clip(rgb,0,255).astype(np.uint8),alpha)),'RGBA')


class GlobeSparseShadingTests(unittest.TestCase):
    def test_full_pixel_equivalence(self):
        for d in (80,81,120,179,240):
            for kind in ('hp','mp'):
                for steps in (None,0,1,9,31,50,89,99,100):
                    with self.subTest(d=d,kind=kind,steps=steps):
                        expected=reference_liquid(kind,d,steps)
                        actual=liquid_layer(kind,d,steps)
                        self.assertEqual(actual.tobytes(),expected.tobytes())
                        # Ensure even the final downsampled alpha bytes match.
                        self.assertEqual(premultiplied_bgra(actual.resize((d,d),Image.Resampling.LANCZOS)),
                                         premultiplied_bgra(expected.resize((d,d),Image.Resampling.LANCZOS)))

    def test_coordinate_cache_uses_readonly_scanline_views(self):
        for d in (80,120,240):
            x,y,*_=art_layers(d)
            n=d*3
            axis=(np.arange(n,dtype=np.float32)+.5)*2/n-1
            old_x,old_y=np.meshgrid(axis,axis)
            np.testing.assert_array_equal(x,old_x)
            np.testing.assert_array_equal(y,old_y)
            self.assertEqual(x.strides[0],0)
            self.assertEqual(y.strides[1],0)
            self.assertTrue(np.shares_memory(x,y))
            self.assertFalse(x.flags.writeable)
            self.assertFalse(y.flags.writeable)

    def test_every_fill_step_matches_full_grid_reference(self):
        # All quantized steps at the minimum supported size; the existing
        # wider-size matrix also covers different coordinate rounding.
        for kind in ('hp','mp'):
            for steps in range(101):
                with self.subTest(kind=kind,steps=steps):
                    self.assertEqual(liquid_layer(kind,80,steps).tobytes(),
                                     reference_liquid(kind,80,steps).tobytes())

    def test_static_art_cache_retains_two_active_sizes_with_recent_resize(self):
        art_layers.cache_clear()
        hp=art_layers(100);mp=art_layers(180)
        for size in (110,120,130,140,150):
            art_layers(size)
            self.assertIs(art_layers(100),hp)
            self.assertIs(art_layers(180),mp)
            self.assertEqual(art_layers.cache_info().currsize,3)
        before=art_layers.cache_info()
        art_layers(110)
        self.assertEqual(art_layers.cache_info().misses,before.misses+1)
        self.assertEqual(art_layers.cache_info().currsize,3)
        art_layers.cache_clear()

    def test_scanline_shader_matches_previous_sparse_shader(self):
        from benchmark_hud import previous_scanline_liquid
        # Compare the actual prior sparse implementation, independently
        # of the full-grid reference, on odd sizes and non-round fills.
        for d in (83,127,181,239):
            for kind in ('hp','mp'):
                for steps in (1,17,38,63,88,100):
                    with self.subTest(d=d,kind=kind,steps=steps):
                        self.assertEqual(liquid_layer(kind,d,steps).tobytes(),
                                         previous_scanline_liquid(kind,d,steps).tobytes())

    def test_indexed_partial_fill_matches_immediate_previous_shader(self):
        from benchmark_hud import previous_boolean_liquid
        for d in (80,113,180,240):
            for kind in ('hp','mp'):
                for steps in (1,7,17,31,32,49,50,51,89):
                    with self.subTest(d=d,kind=kind,steps=steps):
                        self.assertEqual(liquid_layer.__wrapped__(kind,d,steps).tobytes(),
                                         previous_boolean_liquid(kind,d,steps).tobytes())

    def test_sparse_coordinates_only_used_within_measured_low_fill_range(self):
        from unittest.mock import patch
        from ornate_globe import glass_reflection,INDEXED_FILL_MAX
        self.assertEqual(INDEXED_FILL_MAX,31)
        glass_reflection(80)
        for steps,expected in ((0,0),(1,1),(31,1),(32,0),(50,0),(100,0)):
            with self.subTest(steps=steps),patch('ornate_globe.np.nonzero',wraps=np.nonzero) as sparse:
                liquid_layer.__wrapped__('hp',80,steps)
                self.assertEqual(sparse.call_count,expected)
