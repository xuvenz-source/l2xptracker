"""Chat panel auto-fit preserves physical row alignment and rejects ambiguity."""
import unittest
import numpy as np
from chat_style import fit_chat_panel,row_alignment,aligned_rows,CUSTOM_COLOURS

def panel(pitch=17):
    h=8+5*pitch+9+25
    r=np.zeros((h,260,3),np.uint8)
    for i in range(6):
        top=8+i*pitch
        for x in range(24,180,7):
            r[top:top+9,x:x+4]=(255,0,255) if i%2==0 else (255,255,0)
        r[top+2,4:15]=(176,155,121)
    r[3,4:15]=(176,155,121)
    r[-3,4:15]=(176,155,121)
    return r

class ChatAutoFitTests(unittest.TestCase):
    def test_all_sizes_and_no_trailing_empty_slots(self):
        for configured,actual in ((16,16),(17,17),(19,22)):
            with self.subTest(pitch=actual):
                rgb=panel(actual)
                r,p,count=fit_chat_panel(rgb,configured,CUSTOM_COLOURS)
                self.assertEqual((p,count),(actual,6))
                self.assertEqual((r['left'],r['top'],r['width']),(0,0,260))
                self.assertLess(r['height'],len(rgb))
                cropped=rgb[:r['height']]
                alignment=row_alignment(cropped,configured,CUSTOM_COLOURS)
                masks,rows=aligned_rows(cropped,*alignment[:2],CUSTOM_COLOURS)
                self.assertEqual(rows.shape[1],actual)
                self.assertGreater(masks[-1].sum(),100)
                self.assertGreaterEqual(r['height'],8+5*actual+9)
    def test_offset_and_width_preserved(self):
        rgb=panel();r,_,_=fit_chat_panel(rgb,17,CUSTOM_COLOURS)
        padded=np.pad(rgb,((4,4),(10,10),(0,0)))
        q,_,_=fit_chat_panel(padded,17,CUSTOM_COLOURS)
        self.assertEqual(q['height'],r['height']+4)
        self.assertEqual(q['width'],280)
    def test_reject_blank_sparse_clipped_and_two_panels(self):
        rgb=panel()
        cases=[np.zeros_like(rgb),rgb[:8+5*17+7],np.concatenate([rgb,rgb]),np.pad(rgb,((0,60),(0,0),(0,0)))]
        sparse=np.zeros_like(rgb);sparse[8:17]=rgb[8:17];cases.append(sparse)
        for i,case in enumerate(cases):
            with self.subTest(case=i):self.assertIsNone(fit_chat_panel(case,17,CUSTOM_COLOURS))

    def test_capture_union_matches_original_nearest_colour_masks(self):
        from chat_style import palette_union,pixel_masks,DEFAULT_COLOURS,styled_rows
        rng=np.random.default_rng(6329)
        # Include shared colours, close colours, greys, and chroma/brightness
        # thresholds, not merely the well-separated default palette.
        palettes=(CUSTOM_COLOURS,DEFAULT_COLOURS,
                  dict(xp='#647886',adena='#647887',item='#808080',other='#000000',consumable='#FFFFFF'),
                  dict(xp='#63001D',adena='#64001E',item='#C8B4A9',consumable='#B09B79',other='#B09B79'))
        for colours in palettes:
            targets=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in colours.values()],np.int16)
            noisy=targets[rng.integers(0,len(targets),(73,89))]
            noisy=np.clip(noisy+rng.integers(-60,61,noisy.shape),0,255).astype(np.uint8)
            random=rng.integers(0,256,(73,89,3),dtype=np.uint8)
            for rgb in (noisy,random,random[:,::-2,::-1],panel()):
                for tolerance in (0,22,25,30,40,55,100,255):
                    with self.subTest(colours=colours,tolerance=tolerance,shape=rgb.shape):
                        expected=np.logical_or.reduce(list(pixel_masks(rgb,colours,tolerance).values()))
                        actual=palette_union(rgb,colours,tolerance)
                        np.testing.assert_array_equal(actual,expected)
                        n=len(expected)//17
                        np.testing.assert_array_equal(styled_rows(rgb,17,colours,tolerance),
                                                      expected[:n*17].reshape(n,17,rgb.shape[1]))

    def test_capture_union_preserves_top_padding_and_complete_bottom_rows(self):
        from chat_style import pixel_masks,row_bounds
        rgb=panel()
        for pitch in (16,17,19):
            for phase in range(pitch):
                start,end=row_bounds(len(rgb),pitch,phase)
                cropped=rgb[max(0,start):end]
                if start<0:cropped=np.pad(cropped,((-start,0),(0,0),(0,0)))
                expected=np.logical_or.reduce(list(pixel_masks(cropped,CUSTOM_COLOURS,25).values()))
                masks,rows=aligned_rows(rgb,pitch,phase,CUSTOM_COLOURS)
                np.testing.assert_array_equal(rows.reshape(cropped.shape),cropped)
                np.testing.assert_array_equal(masks.reshape(expected.shape),expected)

    def test_alignment_and_autofit_match_reference_union(self):
        from unittest.mock import patch
        from chat_style import pixel_masks,DEFAULT_COLOURS,bottom_clipped
        rng=np.random.default_rng(6336)
        for pitch in (16,17,19,22):
            for colours in (CUSTOM_COLOURS,DEFAULT_COLOURS,
                           dict(xp='#A0A0A0',adena='#A1A1A1',item='#A2A2A2',consumable='#B09B79',other='#B09B79')):
                frame=panel(pitch)
                beige=frame.copy()
                beige[beige.any(axis=2)]=(176,155,121)
                noisy=frame.copy()
                noise=rng.integers(0,20,noisy.shape,dtype=np.uint8)
                noisy=np.clip(noisy.astype(np.int16)+noise,0,255).astype(np.uint8)
                for rgb in (frame,beige,noisy,frame[:pitch],frame[:,::-1]):
                    def reference(img,palette,tolerance=40):
                        return np.logical_or.reduce(list(pixel_masks(img,palette,tolerance).values()))
                    with patch('chat_style.palette_union',side_effect=reference):
                        expected=(row_alignment(rgb,pitch,colours),fit_chat_panel(rgb,pitch,colours))
                    self.assertEqual((row_alignment(rgb,pitch,colours),fit_chat_panel(rgb,pitch,colours)),expected)

    def test_alignment_keeps_nearest_ownership_for_bright_anchors(self):
        from unittest.mock import patch
        from chat_style import _pixel_ownership,palette_groups
        rgb=panel()
        rgb[rgb.any(axis=2)]=(176,155,121)
        with patch('chat_style._pixel_ownership',wraps=_pixel_ownership) as masks:
            self.assertTrue(row_alignment(rgb,17,CUSTOM_COLOURS)[2])
            # The first pass must retain per-colour ownership; the fallback
            # full palette no longer needs a second nearest-colour pass.
            masks.assert_called_once_with(rgb,palette_groups(CUSTOM_COLOURS),30)
