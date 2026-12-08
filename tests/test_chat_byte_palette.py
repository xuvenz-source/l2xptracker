"""Static channel membership tables must not change any foreground pixels."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_style import (CUSTOM_COLOURS,DEFAULT_COLOURS,palette_union,
                        pixel_masks,_reference_masks,_union_byte_plan,
                        palette_cache_summary)

class ChatBytePaletteTests(unittest.TestCase):
    def check_union(self,rgb,palette,tolerance):
        actual=palette_union(rgb,palette,tolerance)
        # Non-Python-int tolerance intentionally selects the old comparison path.
        previous=palette_union(rgb,palette,np.int64(tolerance))
        expected=np.logical_or.reduce(list(_reference_masks(rgb,palette,tolerance).values()))
        np.testing.assert_array_equal(actual,previous)
        np.testing.assert_array_equal(actual,expected)
        self.assertEqual(actual.dtype,np.bool_)

    def test_channel_boundaries_and_residual_brightness_chroma(self):
        values=np.arange(256,dtype=np.uint8)
        a,b=np.meshgrid(values,values,indexing='ij')
        palettes=(CUSTOM_COLOURS,DEFAULT_COLOURS,
                  dict(enumerate(('#101010','#646464','#64552F','#AA8866',
                                  '#90A080','#5F5F80','#FEFEFE','#FFFFFF'))))
        for fixed in (0,22,25,30,40,55,65,99,100,121,155,176,200,230,255):
            for axis in range(3):
                channels=[a,b];channels.insert(axis,np.full_like(a,fixed))
                rgb=np.stack(channels,axis=-1)
                for palette in palettes:
                    for tolerance in (22,25,30,40,55):
                        self.check_union(rgb,palette,tolerance)

    def test_strided_frames_duplicates_arbitrary_palettes_and_fallbacks(self):
        rng=np.random.default_rng(6353)
        raw=rng.integers(0,256,(113,345,4),dtype=np.uint8)
        for n in (1,2,3,5,8,9):
            palette={str(i):'#'+bytes(v).hex().upper() for i,v in enumerate(
                rng.integers(0,256,(n,3),dtype=np.uint8))}
            palette['duplicate']=palette['0']
            for rgb in (raw[:,:,:3][:,:,::-1],raw[::2,::3,:3],raw[:0,:,:3],
                        raw[:,:0,:3],raw[:,:,:3].astype(np.int16)):
                for tolerance in (0,22,25,30,40,55,120,255):
                    self.check_union(rgb,palette,tolerance)

    def test_exact_retained_chat_rows_match_previous_union(self):
        from test_bundle_06352_0748_chat import cases
        for _,_,rgb,_,_ in cases():
            for tolerance in (22,25,30,40,55):
                self.check_union(rgb,CUSTOM_COLOURS,tolerance)

    def test_static_plan_memory_bound_and_no_mutation(self):
        _union_byte_plan.cache_clear()
        self.addCleanup(_union_byte_plan.cache_clear)
        colours=tuple(dict.fromkeys(CUSTOM_COLOURS.values()))
        plan=_union_byte_plan(colours,25)
        self.assertEqual(plan[0].shape,(3,256))
        self.assertEqual(plan[0].nbytes,768)
        self.assertFalse(plan[0].flags.writeable)
        before=plan[0].copy()
        rgb=np.full((19,345,3),255,np.uint8)
        for _ in range(3):palette_union(rgb,CUSTOM_COLOURS,25)
        np.testing.assert_array_equal(plan[0],before)
        self.assertEqual(_union_byte_plan.cache_info().hits,3)
        for i in range(40):
            _union_byte_plan(('#%02X1010'%i,'#FFFFFF'),25)
        info=palette_cache_summary()['union_byte']
        self.assertEqual(info['entries'],32)
        self.assertEqual(info['capacity'],32)
        with patch('chat_style._byte_palette_union',side_effect=AssertionError('Unexpected compact plan')):
            palette_union(rgb,{'one':'#FFFFFF'},25)
            palette_union(rgb,{i:'#%02X1010'%i for i in range(9)},25)
            palette_union(rgb,CUSTOM_COLOURS,26)

    def test_bright_alignment_owners_preserve_competition_and_ties(self):
        from chat_style import bright_owner_mask,palette_groups,row_alignment
        rng=np.random.default_rng(6353)
        palettes=(CUSTOM_COLOURS,{'first':'#C06020','muted':'#A06040','duplicate':'#C06020'},
                  {'muted':'#A06040','first':'#C06020'},
                  {'one':'#FF00FF'},
                  {i:'#%02X0000'%i for i in range(255)})
        for palette in palettes:
            bright=[k for colour,k in palette_groups(palette).items()
                    if max(bytes.fromhex(colour[1:]))-min(bytes.fromhex(colour[1:]))>=120]
            # Include pixels eligible for overlapping colours, first-entry
            # tie breaking, unassigned pixels and a noncontiguous crop.
            rgb=rng.integers(0,256,(81,101,3),dtype=np.uint8)
            rgb[::2,::2]=(176,96,48)
            def reference(image,colours,anchors):
                masks=pixel_masks(image,colours,30)
                result=np.zeros(image.shape[:2],bool)
                for k in anchors:result |= masks[k]
                return result
            for image in (rgb,rgb[:,::2],rgb.astype(np.int16)):
                np.testing.assert_array_equal(bright_owner_mask(image,palette,bright),
                                              reference(image,palette,bright))
                if len(palette)<10:
                    with patch('chat_style.bright_owner_mask',side_effect=reference):
                        expected=row_alignment(image,17,palette)
                    self.assertEqual(row_alignment(image,17,palette),expected)
