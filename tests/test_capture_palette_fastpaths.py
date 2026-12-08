"""Exact capture geometry, including palettes without ownership competition."""
import unittest
from unittest.mock import patch
import numpy as np
from chat_style import (pixel_masks,_reference_masks,palette_groups,palette_union,
                        row_alignment,line_centres,fit_lattice,sparse_phase,CUSTOM_COLOURS,DEFAULT_COLOURS)


def original_alignment(rgb,pitch,colours):
    groups=_reference_masks(rgb,colours,tolerance=30)
    anchors=np.zeros(rgb.shape[:2],dtype=bool)
    for hexcolour,kinds in palette_groups(colours).items():
        colour=[int(hexcolour[i:i+2],16) for i in (1,3,5)]
        if max(colour)-min(colour)>=120:anchors |= groups[kinds]
    centres=line_centres(anchors,pitch)
    result=fit_lattice(centres,pitch)
    if result:return result
    full=np.logical_or.reduce(list(_reference_masks(rgb,colours,22).values()))
    result=fit_lattice(line_centres(full,pitch),pitch)
    if result:
        p,phase,_=result
        if not len(centres) or np.mean(np.abs(((centres-phase-p/2+p/2)%p)-p/2)<=3)>=.8:return result
    return sparse_phase(centres,pitch)


class CapturePaletteFastPathTests(unittest.TestCase):
    def test_uniform_masks_match_reference_at_all_threshold_edges(self):
        rng=np.random.default_rng(6348)
        for colour in ('#FFFFFF','#000000','#B09B79','#FF00FF','#00AAFF','#102030','#123456'):
            colours=dict(xp=colour,item=colour,other=colour)
            target=np.array([int(colour[i:i+2],16) for i in (1,3,5)])
            rgb=np.clip(target+rng.integers(-100,101,(24,128,3)),0,255).astype(np.uint8)
            for sample in (rgb,rgb[:,::-1],rgb[:,::2]):
                for tol in (0,22,30,40,90,127,255):
                    expected=_reference_masks(sample,colours,tol)
                    result=pixel_masks(sample,colours,tol)
                    self.assertEqual(tuple(result),tuple(expected))
                    for k in result:np.testing.assert_array_equal(result[k],expected[k])

    def test_alignment_parity_for_uniform_saturated_and_mixed_palettes(self):
        rng=np.random.default_rng(6349)
        palettes=(
            dict.fromkeys(CUSTOM_COLOURS,'#B09B79'),
            dict.fromkeys(CUSTOM_COLOURS,'#FFFF00'),
            {k:v for k,v in CUSTOM_COLOURS.items() if k!='other'},
            DEFAULT_COLOURS,CUSTOM_COLOURS,
            dict(xp='#FFAA00',other='#CFB574'),
        )
        for palette in palettes:
            targets=[tuple(int(colour[i:i+2],16) for i in (1,3,5)) for colour in palette.values()]
            for pitch in (16,17,19):
                for phase in (0,3,8):
                    for count in (0,1,3,6):
                        rgb=rng.integers(0,50,(140,220,3),dtype=np.uint8)
                        for j in range(count):
                            y=phase+j*pitch+3
                            rgb[y:y+9,8:115]=targets[j%len(targets)]
                        self.assertEqual(row_alignment(rgb,pitch,palette),original_alignment(rgb,pitch,palette))

    def test_only_mixed_palette_needs_nearest_colour_ownership(self):
        rgb=np.zeros((100,180,3),np.uint8)
        from chat_style import _pixel_ownership
        with patch('chat_style._pixel_ownership',wraps=_pixel_ownership) as ownership:
            row_alignment(rgb,17,dict.fromkeys(CUSTOM_COLOURS,'#B09B79'))
            row_alignment(rgb,17,dict(xp='#FF00FF',item='#00FF00'))
            ownership.assert_not_called()
            row_alignment(rgb,17,CUSTOM_COLOURS)
            ownership.assert_called_once()

    def test_compact_owner_storage_preserves_ties_and_unassigned_pixels(self):
        rgb=np.array([[(240,0,240),(250,0,250),(0,0,0),(255,255,0)]],np.uint8)
        palette=dict(first='#FF00FF',second='#E100E1',third='#FFFF00')
        original=_reference_masks(rgb,palette,40)
        with patch('chat_style.np.full',wraps=np.full) as allocate:
            actual=pixel_masks(rgb,palette,40)
        self.assertEqual(allocate.call_args_list[-1].kwargs['dtype'],np.uint8)
        for key in actual:np.testing.assert_array_equal(actual[key],original[key])
        self.assertFalse(any(mask[0,2] for mask in actual.values()))

    def test_generic_owner_storage_retains_more_than_255_colours(self):
        palette={str(i):f'#{i:06X}' for i in range(256)}
        rgb=np.array([[(0,0,255),(0,0,254),(255,255,255)]],np.uint8)
        expected=_reference_masks(rgb,palette,0)
        with patch('chat_style.np.full',wraps=np.full) as allocate:
            actual=pixel_masks(rgb,palette,0)
        self.assertEqual(allocate.call_args_list[-1].kwargs['dtype'],np.int32)
        for key in actual:np.testing.assert_array_equal(actual[key],expected[key])

    def test_palette_cache_report_does_not_create_entries_or_expose_colours(self):
        from chat_style import palette_cache_summary,_ownership_plan,_union_plan,_union_byte_plan
        _ownership_plan.cache_clear();_union_plan.cache_clear();_union_byte_plan.cache_clear()
        self.addCleanup(_ownership_plan.cache_clear);self.addCleanup(_union_plan.cache_clear);self.addCleanup(_union_byte_plan.cache_clear)
        rgb=np.zeros((16,100,3),np.uint8)
        self.assertEqual(palette_cache_summary()['ownership']['entries'],0)
        pixel_masks(rgb,CUSTOM_COLOURS)
        palette_union(rgb,CUSTOM_COLOURS,25)
        first=palette_cache_summary()
        self.assertEqual(first,palette_cache_summary())
        self.assertEqual(first['ownership']['entries'],1)
        self.assertEqual(first['union']['entries'],1)
        pixel_masks(rgb,CUSTOM_COLOURS);palette_union(rgb,CUSTOM_COLOURS,25)
        next_report=palette_cache_summary()
        self.assertEqual(first['union_byte']['entries'],1)
        for name in first:
            # A warm byte plan does not consult its underlying threshold plan.
            self.assertEqual(next_report[name]['hits'],first[name]['hits']+(name!='union'))
            self.assertEqual(set(first[name]),{'hits','misses','entries','capacity'})
        first['union']['entries']=999
        self.assertEqual(palette_cache_summary()['union']['entries'],1)
