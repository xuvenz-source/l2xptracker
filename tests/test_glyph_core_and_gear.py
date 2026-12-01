"""Shared exact glyph primitives and pixel-identical HUD gear rendering."""
import ctypes as c
from ctypes import wintypes as w
import unittest
from unittest.mock import Mock
import numpy as np

from glyph_core import add_variants,distinct_spellings
from hud import Hud,GEAR_ROWS,GEAR_RUNS
from chat_glyphs import inventory,glyph_index
from paired_glyphs import profile_index


class GlyphCoreTests(unittest.TestCase):
    def test_index_matches_original_corpus_at_both_heights(self):
        for height in (9,12):
            expected={}
            for profile,thresholds in inventory().items():
                for threshold,labels in thresholds.items():
                    specific={}
                    for label,variants in labels.items():
                        for h,width,bits in variants:
                            if h>height:continue
                            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*width).reshape(h,width)
                            key=np.packbits(np.pad(mask,((0,height-h),(0,0)))).tobytes()
                            specific.setdefault(width,{}).setdefault(key,set()).add(label)
                            expected.setdefault(width,{}).setdefault(key,set()).add(label)
                    self.assertEqual(profile_index(profile,int(threshold),height),specific)
            self.assertEqual(glyph_index(height),expected)

    def test_distinct_spellings_preserves_ambiguity_and_joined_groups(self):
        one=np.ones((9,1),bool)
        word=np.concatenate((one,np.zeros((9,1),bool),one),axis=1)
        single=np.packbits(one).tobytes();joined=np.packbits(word).tobytes()
        for ordered in (False,True):
            self.assertEqual(distinct_spellings(word,{1:{single:{'l'}},3:{joined:{'ll'}}},ordered_widths=ordered),('ll',))
            self.assertEqual(set(distinct_spellings(word,{1:{single:{'l'}},3:{joined:{'U'}}},ordered_widths=ordered)),{'ll','U'})
            self.assertEqual(distinct_spellings(np.pad(word,((0,0),(1,0))),{1:{single:{'l'}}},ordered_widths=ordered),())
        index={}
        add_variants(index,{'l':[[9,1,single.hex()]],'I':[[9,1,single.hex()]]},12)
        self.assertEqual(next(iter(index[1].values())),{'l','I'})


class GearRenderingTests(unittest.TestCase):
    def test_batched_rectangles_are_pixel_identical(self):
        expected={(x,y) for y,row in enumerate(GEAR_ROWS) for x,ch in enumerate(row) if ch=='#'}
        actual={(x,y) for a,b,r,d in GEAR_RUNS for y in range(b,d) for x in range(a,r)}
        self.assertEqual(actual,expected)
        self.assertLess(len(GEAR_RUNS),len(expected)//2)
        h=Hud.__new__(Hud);h.u=Mock();h.on_settings=Mock();h.lock_brush=3
        painted=set()
        def fill(dc,rect,brush):
            r=c.cast(rect,c.POINTER(w.RECT)).contents
            painted.update((x,y) for y in range(r.top,r.bottom) for x in range(r.left,r.right))
        h.u.FillRect.side_effect=fill
        h.paint_gear(1,(0,0,14,14))
        self.assertEqual(painted,expected)
        self.assertEqual(h.u.FillRect.call_count,len(GEAR_RUNS))
