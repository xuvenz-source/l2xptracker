"""Shared exact glyph primitives and pixel-identical HUD gear rendering."""
import ctypes as c
from ctypes import wintypes as w
import unittest
from unittest.mock import Mock,patch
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
                    # Yellow-only additions are intentionally outside the
                    # pooled corpus; independently reconstruct their keys.
                    if profile=='adena' and int(threshold) in (180,195):
                        records=[('V',7,'82851222450a0c10')]
                        if int(threshold)==195:records.append(('O',8,'3c428181818180423c'))
                        for label,width,bits in records:
                            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=9*width).reshape(9,width)
                            key=np.packbits(np.pad(mask,((0,height-9),(0,0)))).tobytes()
                            existing=specific.get(width,{}).get(key,set())
                            self.assertTrue(not existing or existing=={label},(profile,threshold,label))
                            specific.setdefault(width,{}).setdefault(key,set()).add(label)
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

    def test_next_ink_table_matches_original_blank_walk(self):
        from glyph_core import next_ink_columns
        from itertools import product
        for n in range(9):
            for columns in product((False,True),repeat=n):
                expected=[]
                for start in range(n+1):
                    pos=start
                    while pos<n and not columns[pos]:pos+=1
                    expected.append(pos)
                self.assertEqual(next_ink_columns(columns),expected)

    def test_boundary_table_segmentation_parity_on_recorded_yellow_words(self):
        from glyph_core import next_ink_columns
        from paired_glyphs import paired_word_details,_paired_packed
        from shared_item import _aligned_item_layout
        from yellow_stack_06346_data import cases as old
        from yellow_stack_06346_1106_data import cases as new
        def original(ink):
            result=[]
            for start in range(len(ink)+1):
                pos=start
                while pos<len(ink) and not ink[pos]:pos+=1
                result.append(pos)
            return result
        words=[]
        for _,_,row,*_ in (*old(),*new()):
            layout=_aligned_item_layout(row,'adena')
            if layout is None:continue
            lo,hi,spans=layout
            for a,b in spans:
                words.append((lo[:,a:b],hi[:,a:b]))
        def evaluate():
            return [(distinct_spellings(lo,glyph_index(lo.shape[0]),ordered_widths=True),
                     paired_word_details(lo,hi,'adena'),
                     paired_word_details(lo,hi,'adena',max_gap=4)) for lo,hi in words]
        _paired_packed.cache_clear()
        self.addCleanup(_paired_packed.cache_clear)
        with patch('glyph_core.next_ink_columns',original),patch('paired_glyphs.next_ink_columns',original):
            baseline=evaluate()
        _paired_packed.cache_clear()
        self.assertEqual(evaluate(),baseline)
        self.assertGreater(len(words),100)

    def test_reverse_boundary_lookup_matches_original_backward_walk(self):
        from itertools import product
        from glyph_core import next_ink_columns
        for n in range(9):
            for columns in product((False,True),repeat=n):
                reverse=next_ink_columns(columns[::-1])
                for start in range(n+1):
                    expected=start
                    while expected>0 and not columns[expected-1]:expected-=1
                    self.assertEqual(n-reverse[n-start],expected)

    def test_partial_anchor_boundary_parity_on_recorded_words(self):
        from paired_glyphs import partial_word_prefix,partial_word_suffix,partial_word_pattern
        from shared_item import _aligned_item_layout
        from yellow_stack_06346_data import cases as old
        from yellow_stack_06346_1106_data import cases as new
        def original(ink):
            result=[]
            for start in range(len(ink)+1):
                pos=start
                while pos<len(ink) and not ink[pos]:pos+=1
                result.append(pos)
            return result
        words=[]
        for _,_,row,*_ in (*old(),*new()):
            layout=_aligned_item_layout(row,'adena')
            if layout is None:continue
            lo,hi,spans=layout
            for a,b in spans:words.append((lo[:,a:b],hi[:,a:b]))
        def evaluate():
            return [(partial_word_prefix(lo,hi,'adena'),
                     partial_word_suffix(lo,hi,'adena',terminal=True),
                     partial_word_pattern(lo,hi,'adena'),
                     partial_word_pattern(lo,hi,'adena',terminal=True),
                     partial_word_pattern(lo,hi,'adena',digits=True)) for lo,hi in words]
        with patch('paired_glyphs.next_ink_columns',original):
            baseline=evaluate()
        self.assertEqual(evaluate(),baseline)
        self.assertGreater(len(words),100)

    def test_segmentation_releases_word_mask_without_cyclic_gc(self):
        import gc,weakref
        from glyph_core import memoized_paths
        def exercise():
            word=np.ones((9,1),bool)
            ref=weakref.ref(word)
            bits=np.packbits(word).tobytes()
            self.assertEqual(distinct_spellings(word,{1:{bits:{'l'}}}),('l',))
            return ref
        def captured_search():
            word=np.ones((9,1),bool)
            ref=weakref.ref(word)
            calls=[]
            def search(recurse,pos):
                calls.append(pos)
                if pos==1:return int(word.sum())
                return recurse(recurse,1)+recurse(recurse,1)
            self.assertEqual(memoized_paths(search,0),18)
            self.assertEqual(calls,[0,1])
            return ref
        enabled=gc.isenabled()
        gc.disable()
        try:
            self.assertIsNone(exercise()())
            self.assertIsNone(captured_search()())
        finally:
            if enabled:gc.enable()

    def test_acyclic_search_matches_previous_recursive_cache_on_corpus(self):
        from functools import lru_cache
        from paired_glyphs import paired_word_details,_paired_packed,THRESHOLDS
        from chat_glyph_data import GLYPHS_06344,GLYPHS_06344_EXTENDED
        def previous(search,start):
            @lru_cache(maxsize=None)
            def visit(recurse,pos):return search(recurse,pos)
            return visit(visit,start)
        cases=[]
        for _,profile,label,h,w,lo,hi in (*GLYPHS_06344,*GLYPHS_06344_EXTENDED):
            a,b=(np.unpackbits(np.frombuffer(bytes.fromhex(bits),np.uint8),count=h*w).reshape(h,w).astype(bool) for bits in (lo,hi))
            for height in (h,12):
                if height<h:continue
                low,high=(np.pad(mask,((0,height-h),(0,0))) for mask in (a,b))
                cases.append((profile,low,high))
                changed=high.copy()
                changed[tuple(np.argwhere(changed)[0])]=False
                cases.append((profile,low,changed))
        def evaluate():
            result=[]
            for profile,low,high in cases:
                result.append(distinct_spellings(low,glyph_index(low.shape[0]),ordered_widths=True))
                if profile in THRESHOLDS:
                    result.append(paired_word_details(low,high,profile))
            return result
        _paired_packed.cache_clear()
        self.addCleanup(_paired_packed.cache_clear)
        with patch('glyph_core.memoized_paths',previous),patch('paired_glyphs.memoized_paths',previous):
            expected=evaluate()
        _paired_packed.cache_clear()
        self.assertEqual(evaluate(),expected)
        self.assertGreater(len(expected),300)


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
